"""
Word-Level Transcription Bridge (HyperFrames Parakeet / Whisper)
----------------------------------------------------------------
Wraps `hyperframes transcribe` (v0.10.82+) to extract exact word-level timestamps
via on-device Parakeet (`parakeet-tdt-0.6b-v3-int8`) or Whisper, or import existing
`.json` / `.srt` / `.vtt` transcripts. Feeds exact spoken timestamps into:
  - `kinetic_captions.py` (frame-accurate word-highlight `.ass` & `.srt`)
  - `vo_conform.py` (exact spoken-word boundary slicing for per-cut VO clips)
"""

import difflib
import json
import os
import re
import shutil
import subprocess

SUPPORTED_IMPORT_EXTS = (".json", ".srt", ".vtt")
PARAKEET_CACHE_DIR = os.path.join(
    os.path.expanduser("~"), ".cache", "hyperframes", "parakeet", "parakeet-tdt-0.6b-v3-int8"
)
# Parakeet v3 covers 25 European languages; Hindi / Hinglish should route to multilingual Whisper
HINGLISH_ALIASES = {"hi", "hin", "hindi", "hinglish", "hi-en", "hi_in"}
TRANSCRIPT_CANDIDATE_RELPATHS = (
    os.path.join("vo_editing", "transcript_words.json"),
    os.path.join("vo_editing", "transcript.json"),
    "transcript_words.json",
    "transcript.json",
)


def _get_npx_cmd():
    if os.name == "nt":
        return shutil.which("npx.cmd") or shutil.which("npx")
    return shutil.which("npx")


def _hf_env():
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    return env


def _is_parakeet_cached():
    return os.path.isdir(PARAKEET_CACHE_DIR) and any(
        os.path.isfile(os.path.join(PARAKEET_CACHE_DIR, f))
        for f in os.listdir(PARAKEET_CACHE_DIR)
    )


def check_transcribe_readiness():
    """Fast readiness check for HyperFrames CLI and on-device Parakeet model."""
    npx_cmd = _get_npx_cmd()
    parakeet_installed = _is_parakeet_cached()
    whisper_bin = shutil.which("whisper-cli") or shutil.which("whisper-cpp") or shutil.which("whisper")
    return {
        "npx_available": bool(npx_cmd),
        "npx_cmd": npx_cmd,
        "parakeet_installed": parakeet_installed,
        "parakeet_cache_dir": PARAKEET_CACHE_DIR,
        "whisper_available": bool(whisper_bin),
        "ready_offline": parakeet_installed or bool(whisper_bin),
        "install_parakeet_cmd": (
            f"{npx_cmd or 'npx.cmd'} --yes hyperframes models install parakeet"
        ),
    }


def _norm_token(text):
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _split_cue_into_words(text, start_sec, end_sec):
    """Splits a multi-word caption cue proportionally by character count."""
    tokens = [t for t in str(text or "").strip().split() if t]
    if not tokens:
        return []
    start_sec = max(0.0, float(start_sec))
    end_sec = max(start_sec + 0.04, float(end_sec))
    if len(tokens) == 1:
        return [{"text": tokens[0], "start": round(start_sec, 3), "end": round(end_sec, 3)}]

    total_chars = max(1, sum(max(1, len(t)) for t in tokens))
    span = end_sec - start_sec
    cursor = start_sec
    out = []
    for i, tok in enumerate(tokens):
        dur = span * (max(1, len(tok)) / float(total_chars))
        w_end = end_sec if i == len(tokens) - 1 else min(end_sec, cursor + dur)
        out.append({"text": tok, "start": round(cursor, 3), "end": round(max(cursor + 0.02, w_end), 3)})
        cursor = w_end
    return out


def normalize_transcript_words(raw_data):
    """
    Normalizes HyperFrames transcript JSON, OpenAI Whisper JSON, or cue lists
    into a clean monotonic list of `{"text", "start", "end", "id"}` word dicts.
    """
    entries = []
    if isinstance(raw_data, list):
        entries = raw_data
    elif isinstance(raw_data, dict):
        if isinstance(raw_data.get("words"), list):
            entries = raw_data["words"]
        elif isinstance(raw_data.get("segments"), list):
            for seg in raw_data["segments"]:
                if isinstance(seg, dict) and isinstance(seg.get("words"), list) and seg["words"]:
                    entries.extend(seg["words"])
                elif isinstance(seg, dict) and seg.get("text"):
                    entries.append({
                        "text": seg["text"],
                        "start": seg.get("start", 0.0),
                        "end": seg.get("end", 0.0),
                    })
        elif isinstance(raw_data.get("transcript"), list):
            entries = raw_data["transcript"]

    words = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        raw_text = item.get("text") or item.get("word") or ""
        if not str(raw_text).strip():
            continue
        try:
            st = float(item.get("start", item.get("start_sec", 0.0)))
            et = float(item.get("end", item.get("end_sec", st + 0.08)))
        except (TypeError, ValueError):
            continue
        words.extend(_split_cue_into_words(raw_text, st, et))

    # Enforce monotonic ordering and attach stable ids
    cleaned = []
    prev_end = 0.0
    for idx, w in enumerate(words):
        st = max(0.0, float(w["start"]))
        et = float(w["end"])
        if st < prev_end - 0.02:
            st = prev_end
        if et <= st:
            et = st + 0.04
        prev_end = et
        cleaned.append({
            "id": f"w{idx}",
            "text": w["text"].strip(),
            "start": round(st, 3),
            "end": round(et, 3),
        })
    return cleaned


def load_transcript_words(project_dir, explicit_path=None):
    """
    Loads existing word-level transcript JSON from explicit_path or standard
    project locations. Returns (words_list, resolved_path) or ([], None).
    """
    candidates = []
    if explicit_path:
        candidates.append(explicit_path)
    if project_dir:
        base = os.path.abspath(project_dir)
        for rel in TRANSCRIPT_CANDIDATE_RELPATHS:
            candidates.append(os.path.join(base, rel))

    for cand in candidates:
        if not cand or not os.path.isfile(cand):
            continue
        try:
            with open(cand, "r", encoding="utf-8") as f:
                data = json.load(f)
            words = normalize_transcript_words(data)
            if words:
                return words, os.path.abspath(cand)
        except Exception:
            continue
    return [], None


def save_transcript_words(words, output_path, meta=None):
    """Saves normalized word timestamps alongside optional engine metadata."""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    payload = {
        "schema": "herotake_transcript_words_v1",
        "word_count": len(words),
        "meta": meta or {},
        "words": words,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return os.path.abspath(output_path)


def _extract_json_from_stdout(stdout_text):
    """Extracts the final JSON object from CLI stdout (tolerates leading log lines)."""
    text = (stdout_text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except Exception:
                continue
    return None


def transcribe_audio_word_level(
    input_path,
    output_dir=None,
    engine="auto",
    language=None,
    model="small.en",
    to_srt_path=None,
    allow_runtime_install=False,
    optional=True,
    timeout_sec=300,
):
    """
    Runs `hyperframes transcribe` on audio/video or imports `.json`/`.srt`/`.vtt`.
    Writes normalized `transcript_words.json` into `output_dir` (defaults to
    `<input_dir>`). Always degrades gracefully without crashing when models are
    missing and `optional=True`.
    """
    if not input_path or not os.path.isfile(input_path):
        return {"status": "error", "message": f"Input file not found: {input_path}", "words": []}

    abs_input = os.path.abspath(input_path)
    out_dir = os.path.abspath(output_dir or os.path.dirname(abs_input))
    os.makedirs(out_dir, exist_ok=True)
    normalized_out = os.path.join(out_dir, "transcript_words.json")

    ext = os.path.splitext(abs_input)[1].lower()
    # Direct local JSON fast-path (avoids spawning npx for already-transcribed JSON)
    if ext == ".json":
        try:
            with open(abs_input, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            words = normalize_transcript_words(raw_data)
            if words:
                save_transcript_words(words, normalized_out, meta={"engine": "imported_json", "source": abs_input})
                return {
                    "status": "ok",
                    "engine": "imported_json",
                    "language": language,
                    "word_count": len(words),
                    "transcript_path": normalized_out,
                    "words": words,
                }
        except Exception as exc:
            return {"status": "error", "message": f"Failed to parse JSON transcript: {exc}", "words": []}

    readiness = check_transcribe_readiness()
    if not readiness["npx_available"]:
        return {
            "status": "unavailable",
            "message": "npx.cmd/npx not found; cannot invoke hyperframes transcribe.",
            "words": [],
        }

    # Resolve Hinglish/Hindi routing: Parakeet v3 covers European languages only
    lang_norm = str(language or "").strip().lower()
    eff_engine = str(engine or "auto").strip().lower()
    eff_language = None
    eff_model = str(model or "small.en").strip()
    routing_note = None

    if lang_norm in HINGLISH_ALIASES:
        eff_language = "hi"
        if eff_engine in ("auto", "parakeet"):
            eff_engine = "whisper"
            routing_note = "Hindi/Hinglish detected: routed to multilingual Whisper (Parakeet v3 covers European languages)."
        if eff_model.endswith(".en"):
            eff_model = eff_model[:-3] or "small"
    elif lang_norm:
        eff_language = lang_norm

    is_transcript_import = ext in SUPPORTED_IMPORT_EXTS
    if not is_transcript_import and not allow_runtime_install and eff_engine == "parakeet" and not readiness["parakeet_installed"]:
        return {
            "status": "unavailable",
            "message": f"Parakeet model not installed. Run: {readiness['install_parakeet_cmd']}",
            "install_cmd": readiness["install_parakeet_cmd"],
            "words": [],
        }

    cmd = [readiness["npx_cmd"], "--yes", "hyperframes", "transcribe", abs_input, "-d", out_dir, "--json"]
    if not is_transcript_import:
        cmd.extend(["--engine", eff_engine])
        if eff_engine == "whisper" or eff_engine == "auto":
            cmd.extend(["--model", eff_model])
        if eff_language:
            cmd.extend(["--language", eff_language])
        if not allow_runtime_install:
            cmd.append("--no-runtime-install")
        if optional:
            cmd.append("--optional")
    if to_srt_path and not is_transcript_import:
        os.makedirs(os.path.dirname(os.path.abspath(to_srt_path)), exist_ok=True)
        cmd.extend(["--to", "srt", "-o", os.path.abspath(to_srt_path)])

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_hf_env(),
            timeout=max(10, int(timeout_sec)),
        )
    except subprocess.TimeoutExpired:
        return {"status": "error", "message": f"hyperframes transcribe timed out after {timeout_sec}s", "words": []}
    except Exception as exc:
        return {"status": "error", "message": f"Failed to run hyperframes transcribe: {exc}", "words": []}

    parsed = _extract_json_from_stdout(proc.stdout)
    hf_transcript_path = None
    if isinstance(parsed, dict):
        if parsed.get("ok") is False:
            err = parsed.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else str(err)
            return {
                "status": "unavailable" if optional else "error",
                "message": msg or proc.stderr.strip() or "Transcription failed.",
                "install_cmd": readiness["install_parakeet_cmd"],
                "words": [],
            }
        hf_transcript_path = parsed.get("transcriptPath")

    if not hf_transcript_path:
        fallback_path = os.path.join(out_dir, "transcript.json")
        if os.path.isfile(fallback_path):
            hf_transcript_path = fallback_path

    if not hf_transcript_path or not os.path.isfile(hf_transcript_path):
        msg = proc.stderr.strip() or proc.stdout.strip() or "No transcript generated (runtime/model unavailable)."
        return {
            "status": "unavailable" if (optional or proc.returncode == 0) else "error",
            "message": msg,
            "install_cmd": readiness["install_parakeet_cmd"],
            "words": [],
        }

    with open(hf_transcript_path, "r", encoding="utf-8") as f:
        raw_transcript = json.load(f)
    words = normalize_transcript_words(raw_transcript)
    if not words:
        return {
            "status": "unavailable" if optional else "error",
            "message": "Transcript contained zero timed words.",
            "words": [],
        }

    meta = {
        "engine": (parsed or {}).get("engine") or ("import_" + ext.lstrip(".") if is_transcript_import else eff_engine),
        "model": eff_model if (not is_transcript_import and eff_engine == "whisper") else ("parakeet-tdt-0.6b-v3" if eff_engine == "parakeet" else None),
        "language": eff_language,
        "source": abs_input,
        "raw_transcript_path": os.path.abspath(hf_transcript_path),
    }
    if routing_note:
        meta["routing_note"] = routing_note

    save_transcript_words(words, normalized_out, meta=meta)
    srt_out_final = None
    if to_srt_path:
        if os.path.isfile(to_srt_path):
            srt_out_final = os.path.abspath(to_srt_path)
        else:
            from .kinetic_captions import generate_srt_from_words
            srt_out_final = os.path.abspath(generate_srt_from_words(words, to_srt_path))
    return {
        "status": "ok",
        "engine": meta["engine"],
        "language": eff_language,
        "routing_note": routing_note,
        "word_count": len(words),
        "transcript_path": normalized_out,
        "srt_path": srt_out_final,
        "words": words,
    }


def _tokens_match(a, b):
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4:
        return difflib.SequenceMatcher(None, a, b).ratio() >= 0.78
    return False


def map_words_to_segments(words, segments):
    """
    Maps real STT word timestamps onto storyboard segments monotonically using
    fuzzy token alignment, falling back to proportional span allocation only for
    segments whose wording was completely improvised.

    Returns a list of dicts aligned 1:1 with `segments`:
      [{"vo_start_sec", "vo_end_sec", "match_mode", "matched_word_count", "words"}, ...]
    """
    if not segments:
        return []
    if not words:
        return []

    total_words = len(words)
    t_total_start = float(words[0]["start"])
    t_total_end = float(words[-1]["end"])
    norm_stt = [_norm_token(w["text"]) for w in words]

    vo_indices = [
        i for i, s in enumerate(segments)
        if (s.get("voiceover_line") or s.get("suggested_voiceover") or "").strip()
    ]
    if not vo_indices:
        vo_indices = list(range(len(segments)))

    # Precompute expected script tokens per VO segment
    seg_tokens = {}
    total_expected = 0
    for i in vo_indices:
        txt = (segments[i].get("voiceover_line") or segments[i].get("suggested_voiceover") or "").strip()
        toks = [_norm_token(t) for t in txt.split() if _norm_token(t)]
        seg_tokens[i] = toks
        total_expected += max(1, len(toks))

    # Find monotonic start/end index spans in `words` for each VO segment
    spans = {}
    cursor = 0
    remaining_expected = total_expected

    for pos, seg_i in enumerate(vo_indices):
        toks = seg_tokens[seg_i]
        exp_len = max(1, len(toks))
        is_last = pos == len(vo_indices) - 1

        if cursor >= total_words:
            spans[seg_i] = (total_words, total_words, "fallback_empty")
            continue

        if is_last:
            spans[seg_i] = (cursor, total_words, "stt_aligned" if toks else "fallback_proportional")
            cursor = total_words
            continue

        # Target end estimate from remaining word ratio
        remaining_stt = total_words - cursor
        est_len = max(1, int(round((exp_len / float(max(1, remaining_expected))) * remaining_stt)))
        target_end = min(total_words, cursor + est_len)

        # Look for best match for this segment's LAST token near target_end,
        # and next segment's FIRST token right after it.
        last_tok = toks[-1] if toks else ""
        next_toks = seg_tokens[vo_indices[pos + 1]]
        next_first = next_toks[0] if next_toks else ""

        search_lo = max(cursor + 1, target_end - max(3, exp_len // 2))
        search_hi = min(total_words, target_end + max(4, exp_len // 2) + 1)

        best_split = None
        best_score = -1.0
        for split_idx in range(search_lo, search_hi):
            score = 0.0
            if last_tok and _tokens_match(norm_stt[split_idx - 1], last_tok):
                score += 2.0
            if next_first and split_idx < total_words and _tokens_match(norm_stt[split_idx], next_first):
                score += 2.0
            # Mild proximity preference so ambiguous repeated words pick closest boundary
            score -= abs(split_idx - target_end) * 0.08
            if score > best_score:
                best_score = score
                best_split = split_idx

        if best_split is not None and best_score >= 1.5:
            spans[seg_i] = (cursor, best_split, "stt_aligned")
            cursor = best_split
        else:
            spans[seg_i] = (cursor, target_end, "stt_proportional_words")
            cursor = target_end

        remaining_expected = max(1, remaining_expected - exp_len)

    # Convert index spans to precise timestamps
    results = []
    last_t = t_total_start
    for i, _seg in enumerate(segments):
        if i not in spans:
            results.append({
                "vo_start_sec": round(last_t, 3),
                "vo_end_sec": round(last_t, 3),
                "match_mode": "silent_broll",
                "matched_word_count": 0,
                "words": [],
            })
            continue
        s_idx, e_idx, mode = spans[i]
        seg_words = words[s_idx:e_idx]
        if seg_words:
            vo_st = round(float(seg_words[0]["start"]), 3)
            vo_et = round(max(vo_st + 0.04, float(seg_words[-1]["end"])), 3)
            last_t = vo_et
        else:
            vo_st = round(last_t, 3)
            vo_et = round(min(t_total_end, last_t), 3)
        results.append({
            "vo_start_sec": vo_st,
            "vo_end_sec": vo_et,
            "match_mode": mode,
            "matched_word_count": len(seg_words),
            "words": seg_words,
        })
    return results
