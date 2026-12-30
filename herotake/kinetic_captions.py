"""
Kinetic Word-Highlight Captions (P3)
------------------------------------
Generates styled Advanced SubStation Alpha (.ass) word-by-word highlight captions
paired with the active HeroTake Overlay Selector Preset (720x1280 @ 60fps default)
alongside standard .srt sidecars in Deliveries/.
"""

import os
from .overlay_engine import OVERLAY_SELECTOR_PRESETS


def _hex_to_ass_bgr(hex_color):
    """Converts '#RRGGBB' to ASS '&H00BBGGRR' color literal."""
    h = str(hex_color or "#FFFFFF").lstrip("#")
    if len(h) != 6:
        return "&H00FFFFFF"
    rr, gg, bb = h[0:2], h[2:4], h[4:6]
    return f"&H00{bb.upper()}{gg.upper()}{rr.upper()}"


def _format_ass_time(seconds):
    """Formats float seconds into ASS timestamp: H:MM:SS.cc"""
    total_cs = max(0, int(round(float(seconds) * 100.0)))
    cs = total_cs % 100
    total_secs = total_cs // 100
    ss = total_secs % 60
    mm = (total_secs // 60) % 60
    hh = total_secs // 3600
    return f"{hh}:{mm:02d}:{ss:02d}.{cs:02d}"


def _chunk_words(words, max_words=4):
    """Splits a word list into punchy vertical-friendly 3-4 word chunks."""
    return [words[i : i + max_words] for i in range(0, len(words), max_words)]


def _chunk_timed_words(word_timestamps, max_words=4, pause_break_sec=0.45):
    """Groups STT word dicts into 3-4 word chunks, breaking on pauses or punctuation."""
    chunks = []
    current = []
    for idx, w in enumerate(word_timestamps):
        if not current:
            current.append(w)
            continue
        prev = current[-1]
        gap = float(w.get("start", 0.0)) - float(prev.get("end", 0.0))
        prev_text = str(prev.get("text", "")).strip()
        punct_break = prev_text.endswith((".", "!", "?", "।"))
        if len(current) >= max_words or gap >= pause_break_sec or punct_break:
            chunks.append(current)
            current = [w]
        else:
            current.append(w)
    if current:
        chunks.append(current)
    return chunks


def _format_srt_time(seconds):
    total_ms = max(0, int(round(float(seconds) * 1000.0)))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    ss = total_s % 60
    mm = (total_s // 60) % 60
    hh = total_s // 3600
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def generate_srt_from_words(word_timestamps, output_filepath, max_words=6):
    """Writes a standard .srt sidecar synced to real STT word timestamps."""
    chunks = _chunk_timed_words(word_timestamps, max_words=max_words, pause_break_sec=0.55)
    lines = []
    for idx, chunk in enumerate(chunks, start=1):
        st = _format_srt_time(chunk[0]["start"])
        et = _format_srt_time(max(float(chunk[0]["start"]) + 0.2, float(chunk[-1]["end"])))
        text = " ".join(str(w["text"]).strip() for w in chunk if str(w.get("text", "")).strip())
        if not text:
            continue
        lines.extend([str(idx), f"{st} --> {et}", text, ""])
    os.makedirs(os.path.dirname(os.path.abspath(output_filepath)), exist_ok=True)
    with open(output_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return output_filepath


def generate_kinetic_ass_captions(
    timeline_cfg,
    output_filepath,
    fps=60.0,
    overlay_preset="everyday_gold",
    width=720,
    height=1280,
    word_timestamps=None,
    transcript_path=None,
):
    """
    Generates an .ass file with word-by-word active highlight styling matching
    the creator's selected OVERLAY_SELECTOR_PRESETS colors.

    When `word_timestamps` (or `transcript_path`) is supplied from HyperFrames
    Parakeet/Whisper transcription, each word highlight lands on its exact spoken
    timestamp. Otherwise falls back to proportional script-word distribution.
    """
    int_fps = int(round(fps)) if round(fps) > 0 else 60
    preset = OVERLAY_SELECTOR_PRESETS.get(
        str(overlay_preset or "everyday_gold").lower(),
        OVERLAY_SELECTOR_PRESETS["everyday_gold"],
    )
    base_ass = _hex_to_ass_bgr(preset.get("line1_color", "#FFFFFF"))
    hi_ass = _hex_to_ass_bgr(preset.get("line2_color", "#F9D807"))

    font_size = max(36, int(round(height * 0.044)))  # ~56px at 720x1280
    margin_v = int(round(height * 0.16))

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {int(width)}",
        f"PlayResY: {int(height)}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: HeroKinetic,Plus Jakarta Sans,{font_size},{base_ass},{hi_ass},&H60000000,&H90000000,-1,0,0,0,100,100,0,0,1,2.5,3.5,2,48,48,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    events = []

    if word_timestamps is None and transcript_path:
        from .transcriber import load_transcript_words
        loaded_words, _ = load_transcript_words(None, explicit_path=transcript_path)
        word_timestamps = loaded_words or None

    if word_timestamps:
        chunks = _chunk_timed_words(word_timestamps, max_words=4, pause_break_sec=0.45)
        for chunk in chunks:
            tokens = [str(w.get("text", "")).strip() for w in chunk]
            for w_idx, w in enumerate(chunk):
                w_st = float(w.get("start", 0.0))
                # Hold word highlight smoothly to next word start when gap is tiny (<0.18s)
                if w_idx + 1 < len(chunk):
                    next_st = float(chunk[w_idx + 1].get("start", w.get("end", w_st + 0.08)))
                    raw_et = float(w.get("end", next_st))
                    w_et = next_st if (next_st - raw_et) <= 0.18 and next_st > w_st else raw_et
                else:
                    w_et = float(w.get("end", w_st + 0.12))
                w_et = max(w_st + 0.04, w_et)

                st_str = _format_ass_time(w_st)
                et_str = _format_ass_time(w_et)
                styled_tokens = []
                for j, tok in enumerate(tokens):
                    if j == w_idx:
                        styled_tokens.append(f"{{\\c{hi_ass}\\fscx110\\fscy110}}{tok}{{\\r}}")
                    else:
                        styled_tokens.append(tok)
                events.append(
                    f"Dialogue: 0,{st_str},{et_str},HeroKinetic,,0,0,0,,{' '.join(styled_tokens)}"
                )
    else:
        segments = timeline_cfg.get("segments", [])
        cursor_sec = 0.0

        for seg in segments:
            dur_sec = seg.get("duration_frames", int_fps * 2) / float(int_fps)
            text = (seg.get("voiceover_line") or seg.get("suggested_voiceover") or "").strip()
            if not text:
                cursor_sec += dur_sec
                continue

            words = text.split()
            chunks = _chunk_words(words, max_words=4)
            total_chars = max(1, sum(len(w) for w in words))

            # Keep slight padding before cut boundary
            active_span = max(0.3, dur_sec - 0.08)
            seg_t = cursor_sec

            for chunk in chunks:
                chunk_chars = max(1, sum(len(w) for w in chunk))
                chunk_dur = active_span * (chunk_chars / float(total_chars))
                word_t = seg_t

                for w_idx, w in enumerate(chunk):
                    w_dur = chunk_dur * (max(1, len(w)) / float(chunk_chars))
                    st_str = _format_ass_time(word_t)
                    et_str = _format_ass_time(word_t + w_dur)

                    styled_tokens = []
                    for j, tok in enumerate(chunk):
                        if j == w_idx:
                            styled_tokens.append(f"{{\\c{hi_ass}\\fscx110\\fscy110}}{tok}{{\\r}}")
                        else:
                            styled_tokens.append(tok)

                    events.append(
                        f"Dialogue: 0,{st_str},{et_str},HeroKinetic,,0,0,0,,{' '.join(styled_tokens)}"
                    )
                    word_t += w_dur

                seg_t += chunk_dur

            cursor_sec += dur_sec

    os.makedirs(os.path.dirname(os.path.abspath(output_filepath)), exist_ok=True)
    with open(output_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(header + events) + "\n")
    return output_filepath
