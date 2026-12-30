"""
Voiceover Conformer & Auto-Breath Trimmer (P1)
----------------------------------------------
Auto-discovers the latest human voiceover recording (including Windows Sound Recordings),
trims dead air and long breaths in pure NumPy/WAV, aligns spoken clauses to confirmed
storyboard cuts, and optionally exports individual Dual-VO speaker-tagged clips into
<Project_Dir>/vo_editing/ for DaVinci Resolve Fairlight tracks A4/A5/A6.
"""

import json
import os
import wave
from pathlib import Path
import numpy as np

from .audio_processor import (
    decode_audio_to_numpy,
    extract_spoken_intervals_from_audio,
)

DEFAULT_RECORDINGS_DIR = str(Path.home() / "Documents" / "Sound Recordings")
AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac")
VO_CANDIDATE_NAMES = (
    "voiceover.wav", "voiceover.mp3", "voiceover.m4a",
    "vo.wav", "vo.mp3", "vo.m4a",
    "narration.wav", "narration.mp3", "narration.m4a",
)


def _write_pcm16_wav(samples_f32, sample_rate, out_path):
    """Writes a 1D float32 [-1, 1] NumPy array to a 16-bit mono PCM WAV file."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    clipped = np.clip(samples_f32, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm16.tobytes())
    return out_path


def discover_latest_vo_recording(project_dir, explicit_vo=None, recordings_dir=DEFAULT_RECORDINGS_DIR):
    """
    Finds the active human voiceover recording in priority order:
    1. Explicit --vo path
    2. Project-local vo_editing/ or <Project_Dir>/ standard filenames
    3. Newest audio file in Windows Sound Recordings folder
    """
    if explicit_vo and os.path.isfile(explicit_vo):
        return os.path.abspath(explicit_vo), "explicit"

    search_roots = [
        os.path.join(project_dir, "vo_editing"),
        project_dir,
    ]
    for root in search_roots:
        if not os.path.isdir(root):
            continue
        for name in VO_CANDIDATE_NAMES:
            cand = os.path.join(root, name)
            if os.path.isfile(cand):
                return os.path.abspath(cand), "project_dir"

    if recordings_dir and os.path.isdir(recordings_dir):
        candidates = []
        for fname in os.listdir(recordings_dir):
            fpath = os.path.join(recordings_dir, fname)
            if os.path.isfile(fpath) and fname.lower().endswith(AUDIO_EXTS):
                candidates.append((os.path.getmtime(fpath), os.path.abspath(fpath)))
        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            return candidates[0][1], "sound_recordings"

    return None, "missing"


def trim_dead_air_and_breaths(
    vo_audio_path,
    output_wav_path,
    min_silence_sec=0.28,
    padding_sec=0.06,
    energy_threshold=0.015,
    crossfade_sec=0.015,
    sample_rate=22050,
):
    """
    Detects spoken clauses, trims dead air / long breaths between clauses,
    applies a short fade-in/fade-out on each clause, and writes vo_conformed.wav.
    Returns (output_wav_path, conformed_intervals, raw_dur_sec, trimmed_dur_sec, audio_conformed).
    """
    audio, sr = decode_audio_to_numpy(vo_audio_path, sample_rate=sample_rate)
    if audio is None or len(audio) == 0:
        return None, [], 0.0, 0.0, np.array([], dtype=np.float32)

    raw_dur = round(len(audio) / float(sr), 3)
    raw_intervals = extract_spoken_intervals_from_audio(
        vo_audio_path,
        min_silence_sec=min_silence_sec,
        energy_threshold=energy_threshold,
    )

    # Fallback if recording is quieter than default threshold
    if not raw_intervals:
        peak = float(np.max(np.abs(audio)))
        if peak > 1e-4:
            adaptive_thresh = max(0.003, peak * 0.08)
            raw_intervals = extract_spoken_intervals_from_audio(
                vo_audio_path,
                min_silence_sec=min_silence_sec,
                energy_threshold=adaptive_thresh,
            )

    if not raw_intervals:
        _write_pcm16_wav(audio, sr, output_wav_path)
        return output_wav_path, [{"start_sec": 0.0, "end_sec": raw_dur, "duration_sec": raw_dur}], raw_dur, raw_dur, audio

    pad_samples = int(padding_sec * sr)
    fade_samples = max(1, int(crossfade_sec * sr))
    gap_samples = int(0.08 * sr)  # clean 80ms breath room between clauses

    chunks = []
    conformed_intervals = []
    cursor_samples = 0

    for idx, iv in enumerate(raw_intervals):
        s_idx = max(0, int(iv["start_sec"] * sr) - pad_samples)
        e_idx = min(len(audio), int(iv["end_sec"] * sr) + pad_samples)
        seg_audio = audio[s_idx:e_idx].copy()
        if len(seg_audio) < fade_samples * 2:
            continue

        ramp = np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
        seg_audio[:fade_samples] *= ramp
        seg_audio[-fade_samples:] *= ramp[::-1]

        if idx > 0 and gap_samples > 0:
            chunks.append(np.zeros(gap_samples, dtype=np.float32))
            cursor_samples += gap_samples

        st_conformed = round(cursor_samples / float(sr), 3)
        chunks.append(seg_audio)
        cursor_samples += len(seg_audio)
        et_conformed = round(cursor_samples / float(sr), 3)

        conformed_intervals.append({
            "clause_index": len(conformed_intervals) + 1,
            "raw_start_sec": iv["start_sec"],
            "raw_end_sec": iv["end_sec"],
            "start_sec": st_conformed,
            "end_sec": et_conformed,
            "duration_sec": round(et_conformed - st_conformed, 3),
        })

    if not chunks:
        _write_pcm16_wav(audio, sr, output_wav_path)
        return output_wav_path, [{"start_sec": 0.0, "end_sec": raw_dur, "duration_sec": raw_dur}], raw_dur, raw_dur, audio

    conformed_audio = np.concatenate(chunks)
    _write_pcm16_wav(conformed_audio, sr, output_wav_path)
    trimmed_dur = round(len(conformed_audio) / float(sr), 3)
    return output_wav_path, conformed_intervals, raw_dur, trimmed_dur, conformed_audio


def align_vo_to_segments(
    conformed_intervals,
    segments,
    conformed_audio,
    sample_rate=22050,
    vo_editing_dir=None,
    apply_cut_durations=False,
    word_timestamps=None,
):
    """
    Maps conformed VO audio to confirmed storyboard segments.
    Uses exact STT word timestamps (via `transcriber.map_words_to_segments`) when
    available; otherwise falls back to proportional spoken word-count slicing.
    Exports per-cut/per-speaker WAV clips into vo_editing/ when vo_editing_dir is given.
    """
    if not segments:
        return [], []

    total_vo_dur = conformed_intervals[-1]["end_sec"] if conformed_intervals else (len(conformed_audio) / float(sample_rate))
    vo_segments = [s for s in segments if (s.get("voiceover_line") or s.get("suggested_voiceover") or "").strip()]
    if not vo_segments:
        vo_segments = list(segments)

    stt_spans = None
    if word_timestamps:
        from .transcriber import map_words_to_segments
        stt_spans = map_words_to_segments(word_timestamps, segments)

    word_counts = []
    for s in vo_segments:
        txt = (s.get("voiceover_line") or s.get("suggested_voiceover") or "").strip()
        word_counts.append(max(1, len(txt.split())))
    total_words = max(1, sum(word_counts))

    alignments = []
    vo_cursor = 0.0
    timeline_cursor = 0.0

    for idx, seg in enumerate(segments):
        seq = seg.get("sequence", idx + 1)
        vo_text = (seg.get("voiceover_line") or seg.get("suggested_voiceover") or "").strip()
        speaker = str(seg.get("speaker") or seg.get("vo_speaker") or "Solo").strip()
        seg_dur = float(seg.get("duration_sec", 2.0))
        match_mode = "proportional_word_count"
        matched_word_count = 0

        if stt_spans is not None and idx < len(stt_spans):
            sp = stt_spans[idx]
            match_mode = sp["match_mode"]
            matched_word_count = sp["matched_word_count"]
            if matched_word_count > 0:
                vo_st = round(max(0.0, sp["vo_start_sec"] - 0.02), 3)
                vo_et = round(min(total_vo_dur, sp["vo_end_sec"] + 0.04), 3)
                alloc_vo_dur = round(max(0.0, vo_et - vo_st), 3)
                vo_cursor = vo_et
            else:
                alloc_vo_dur = 0.0
                vo_st = round(vo_cursor, 3)
                vo_et = vo_st
        elif seg in vo_segments:
            wc = max(1, len(vo_text.split())) if vo_text else 3
            alloc_vo_dur = round((wc / float(total_words)) * total_vo_dur, 3)
            vo_st = round(vo_cursor, 3)
            vo_et = round(min(total_vo_dur, vo_cursor + alloc_vo_dur), 3)
            vo_cursor = vo_et
        else:
            alloc_vo_dur = 0.0
            vo_st = round(vo_cursor, 3)
            vo_et = vo_st

        clip_file = None
        if vo_editing_dir and alloc_vo_dur > 0.05 and len(conformed_audio) > 0:
            s_samp = max(0, int(vo_st * sample_rate))
            e_samp = min(len(conformed_audio), int(vo_et * sample_rate))
            if e_samp > s_samp:
                safe_spk = "".join(c for c in speaker if c.isalnum() or c in ("_", "-")) or "Solo"
                prefix = f"VO_{safe_spk}" if safe_spk.lower() != "solo" else "VO"
                clip_name = f"{prefix}_cut_{int(seq):02d}.wav"
                clip_file = os.path.join(vo_editing_dir, clip_name)
                _write_pcm16_wav(conformed_audio[s_samp:e_samp], sample_rate, clip_file)

        if apply_cut_durations and alloc_vo_dur >= 0.6:
            new_dur = round(max(0.8, alloc_vo_dur + 0.15), 3)
            seg["start_sec"] = round(timeline_cursor, 3)
            seg["end_sec"] = round(timeline_cursor + new_dur, 3)
            seg["duration_sec"] = new_dur
            seg["vo_aligned"] = True
            timeline_cursor = seg["end_sec"]
        else:
            timeline_cursor = round(timeline_cursor + seg_dur, 3)

        seg["vo_clip_start_sec"] = vo_st
        seg["vo_clip_end_sec"] = vo_et
        seg["vo_clip_duration_sec"] = round(vo_et - vo_st, 3)
        seg["vo_alignment_mode"] = match_mode
        if clip_file:
            seg["vo_clip_path"] = clip_file

        alignments.append({
            "sequence": seq,
            "speaker": speaker,
            "word_count": len(vo_text.split()) if vo_text else 0,
            "matched_word_count": matched_word_count,
            "match_mode": match_mode,
            "vo_start_sec": vo_st,
            "vo_end_sec": vo_et,
            "vo_duration_sec": round(vo_et - vo_st, 3),
            "segment_duration_sec": seg.get("duration_sec"),
            "vo_clip_path": clip_file,
        })

    return segments, alignments


def conform_voiceover_to_project(
    project_dir,
    vo_path=None,
    apply_cuts=False,
    run_transcribe=False,
    engine="auto",
    language=None,
    model="small.en",
    transcript_path=None,
    normalize_lufs=True,
    target_lufs=-16.0,
):
    """
    Full P1 VO Conform pipeline for a HeroTake project folder.
    Outputs vo_editing/vo_conformed.wav, per-cut speaker WAVs, optional STT
    vo_editing/transcript_words.json, and vo_conform_report.json.
    """
    project_dir = os.path.abspath(project_dir)
    vo_editing_dir = os.path.join(project_dir, "vo_editing")
    os.makedirs(vo_editing_dir, exist_ok=True)

    resolved_vo, source_kind = discover_latest_vo_recording(project_dir, explicit_vo=vo_path)
    if not resolved_vo:
        return {"status": "missing_vo", "message": "No voiceover recording found in project or Sound Recordings."}

    conformed_wav = os.path.join(vo_editing_dir, "vo_conformed.wav")
    out_wav, intervals, raw_dur, trimmed_dur, conformed_audio = trim_dead_air_and_breaths(
        resolved_vo, conformed_wav
    )

    lufs_report = None
    if normalize_lufs and out_wav and os.path.isfile(out_wav):
        from .audio_processor import normalize_audio_lufs
        lufs_report = normalize_audio_lufs(out_wav, output_path=out_wav, target_lufs=target_lufs)
        reloaded, _sr = decode_audio_to_numpy(out_wav, sample_rate=22050)
        if reloaded is not None and len(reloaded) > 0:
            conformed_audio = reloaded

    from .transcriber import (
        check_transcribe_readiness,
        load_transcript_words,
        transcribe_audio_word_level,
    )

    word_timestamps = []
    resolved_transcript = None
    transcribe_status = "skipped"
    transcribe_engine = None
    transcribe_note = None

    if transcript_path:
        if os.path.splitext(transcript_path)[1].lower() == ".json":
            word_timestamps, resolved_transcript = load_transcript_words(project_dir, explicit_path=transcript_path)
            if word_timestamps:
                transcribe_status = "imported"
                transcribe_engine = "imported_json"
        else:
            tr_res = transcribe_audio_word_level(transcript_path, output_dir=vo_editing_dir, language=language, optional=True)
            if tr_res.get("status") == "ok":
                word_timestamps = tr_res["words"]
                resolved_transcript = tr_res["transcript_path"]
                transcribe_status = "imported"
                transcribe_engine = tr_res.get("engine")
            else:
                transcribe_status = tr_res.get("status", "unavailable")
                transcribe_note = tr_res.get("message")
    else:
        readiness = check_transcribe_readiness()
        should_run_stt = run_transcribe or (out_wav and readiness["parakeet_installed"] and not language)
        if should_run_stt and out_wav:
            tr_res = transcribe_audio_word_level(
                out_wav,
                output_dir=vo_editing_dir,
                engine=engine,
                language=language,
                model=model,
                optional=True,
            )
            if tr_res.get("status") == "ok":
                word_timestamps = tr_res["words"]
                resolved_transcript = tr_res["transcript_path"]
                transcribe_status = "transcribed"
                transcribe_engine = tr_res.get("engine")
                transcribe_note = tr_res.get("routing_note")
            else:
                transcribe_status = tr_res.get("status", "unavailable")
                transcribe_note = tr_res.get("message")
        if not word_timestamps:
            existing_words, existing_path = load_transcript_words(project_dir)
            if existing_words:
                word_timestamps = existing_words
                resolved_transcript = existing_path
                transcribe_status = "reused_cached"
                transcribe_engine = "cached_transcript"

    # Load confirmed segments/script if available
    segments = []
    target_json_path = None
    for cand_name in ("narrative_script.json", "selected_segments.json", "directorial_plan.json"):
        cand = os.path.join(project_dir, cand_name)
        if os.path.isfile(cand):
            target_json_path = cand
            break

    alignments = []
    alignment_mode = "stt_word_timestamps" if word_timestamps else "proportional_word_count"
    if target_json_path:
        with open(target_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        segments = data.get("segments", [])
        segments, alignments = align_vo_to_segments(
            intervals,
            segments,
            conformed_audio,
            vo_editing_dir=vo_editing_dir,
            apply_cut_durations=apply_cuts,
            word_timestamps=word_timestamps or None,
        )
        if apply_cuts:
            data["segments"] = segments
            data["total_duration_sec"] = round(sum(s.get("duration_sec", 0.0) for s in segments), 3)
            with open(target_json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

    speaker_levels = None
    if normalize_lufs and alignments:
        from .audio_processor import normalize_speaker_vo_levels
        speaker_levels = normalize_speaker_vo_levels(vo_editing_dir, target_lufs=target_lufs)

    report = {
        "status": "ok",
        "source_vo": resolved_vo,
        "source_kind": source_kind,
        "conformed_wav": out_wav,
        "raw_duration_sec": raw_dur,
        "trimmed_duration_sec": trimmed_dur,
        "dead_air_removed_sec": round(max(0.0, raw_dur - trimmed_dur), 3),
        "clauses_detected": len(intervals),
        "cuts_aligned": len(alignments),
        "alignment_mode": alignment_mode,
        "transcribe_status": transcribe_status,
        "transcribe_engine": transcribe_engine,
        "transcribe_note": transcribe_note,
        "transcript_path": resolved_transcript,
        "word_count": len(word_timestamps),
        "lufs_normalization": lufs_report,
        "speaker_levels": speaker_levels,
        "apply_cuts": apply_cuts,
        "alignments": alignments,
    }
    report_path = os.path.join(vo_editing_dir, "vo_conform_report.json")
    with open(report_path, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2)
    report["report_path"] = report_path
    return report
