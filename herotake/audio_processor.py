import json
import os
import re
import shutil
import sys
import subprocess
import numpy as np

try:
    from .config import FFMPEG_PATH, get_npx_cmd, get_hf_env
except ImportError:
    try:
        from herotake.config import FFMPEG_PATH, get_npx_cmd, get_hf_env
    except Exception:
        FFMPEG_PATH = "ffmpeg"
        def get_npx_cmd():
            return shutil.which("npx.cmd") or shutil.which("npx") if os.name == "nt" else shutil.which("npx")
        def get_hf_env():
            env = os.environ.copy()
            env["HYPERFRAMES_NO_TELEMETRY"] = "1"
            return env

def decode_audio_to_numpy(audio_path, sample_rate=22050):
    """
    Decodes any audio or video file (MP3, WAV, AAC, M4A, MP4) directly into a 1D NumPy float32 array
    using an in-memory FFmpeg streaming pipe. Zero temporary files, zero extra pip dependencies.
    """
    if not os.path.exists(audio_path):
        return None, 0
        
    cmd = [
        FFMPEG_PATH,
        "-v", "error",
        "-i", audio_path,
        "-f", "f32le",
        "-ac", "1",
        "-ar", str(sample_rate),
        "-"
    ]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        raw_bytes, err = proc.communicate()
        if proc.returncode != 0 or not raw_bytes:
            return None, 0
        audio_data = np.frombuffer(raw_bytes, dtype=np.float32)
        return audio_data, sample_rate
    except Exception as e:
        print(f"[AUDIO] Error decoding audio via FFmpeg: {e}")
        return None, 0

def detect_beats_with_hyperframes(audio_path, timeout_sec=45):
    """
    Runs `hyperframes beats <audio_path> --json` (v0.10.82+) to extract accurate
    musical beat times and BPM. Returns dict or None if unavailable/empty.
    """
    npx_cmd = get_npx_cmd()
    if not npx_cmd or not audio_path or not os.path.isfile(audio_path):
        return None
    try:
        proc = subprocess.run(
            [npx_cmd, "--yes", "hyperframes", "beats", os.path.abspath(audio_path), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=get_hf_env(),
            timeout=timeout_sec,
        )
    except Exception:
        return None
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return None
    try:
        data = json.loads(proc.stdout.strip())
    except Exception:
        return None
    beat_times = [round(float(t), 3) for t in (data.get("beatTimes") or [])]
    if len(beat_times) < 2:
        return None
    bpm = data.get("bpm")
    if bpm is None:
        diffs = np.diff(beat_times)
        valid = diffs[(diffs >= 0.25) & (diffs <= 1.2)]
        bpm = round(60.0 / float(np.median(valid)), 1) if len(valid) > 0 else 120.0
    downbeats = [beat_times[i] for i in range(0, len(beat_times), 4)]
    return {
        "engine": "hyperframes_beats",
        "bpm": round(float(bpm), 1),
        "beat_times": beat_times,
        "downbeats": downbeats,
        "count": len(beat_times),
    }


def detect_music_beats_and_transients(
    audio_path,
    target_fps=60.0,
    prefer_hyperframes=False,
    cache_path=None,
):
    """
    Detects musical beats, percussive transients, and downbeat timecodes from an audio track.
    When `prefer_hyperframes=True`, tries `hyperframes beats --json` first and seamlessly
    falls back to the pure-NumPy onset peak detector if unavailable or too sparse.
    Optionally writes the beat report JSON to `cache_path` (e.g. `<Project_Dir>/beats/music_beats.json`).
    """
    if prefer_hyperframes:
        hf_info = detect_beats_with_hyperframes(audio_path)
        if hf_info:
            audio, sr = decode_audio_to_numpy(audio_path, sample_rate=22050)
            hf_info["duration"] = round(len(audio) / float(sr), 2) if (audio is not None and sr) else 0.0
            hf_info["source_file"] = os.path.abspath(audio_path)
            if cache_path:
                os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as cf:
                    json.dump(hf_info, cf, indent=2)
            return hf_info

    sr = 22050
    audio, sr = decode_audio_to_numpy(audio_path, sample_rate=sr)
    if audio is None or len(audio) == 0:
        return {"engine": "numpy_onset", "bpm": 120.0, "beat_times": [], "downbeats": [], "duration": 0.0}
        
    total_duration = len(audio) / float(sr)
    
    # 1. Compute frame-level RMS energy envelope (hop size ~ 20ms)
    hop_size = int(sr * 0.020)  # 20ms
    frame_len = int(sr * 0.040) # 40ms
    num_frames = max(1, (len(audio) - frame_len) // hop_size)
    
    # Create strided view for fast vectorized RMS computation
    shape = (num_frames, frame_len)
    strides = (audio.strides[0] * hop_size, audio.strides[0])
    frames = np.lib.stride_tricks.as_strided(audio, shape=shape, strides=strides)
    
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-9)
    
    # 2. Compute onset envelope (half-wave rectified first difference of energy)
    diff = np.diff(rms, prepend=rms[0])
    onsets = np.maximum(0, diff)
    
    # Smooth onsets slightly with moving average
    kernel_size = 5
    kernel = np.ones(kernel_size) / kernel_size
    smoothed_onsets = np.convolve(onsets, kernel, mode='same')
    
    # 3. Peak picking: find local maxima above adaptive threshold
    local_mean = np.convolve(smoothed_onsets, np.ones(25) / 25, mode='same')
    local_std = np.std(smoothed_onsets)
    threshold = local_mean + (0.8 * local_std)
    
    peak_indices = []
    min_dist_frames = int(0.22 / 0.020)  # Minimum 220ms between beats (~max 270 BPM)
    last_peak = -min_dist_frames
    
    for i in range(1, len(smoothed_onsets) - 1):
        if smoothed_onsets[i] > threshold[i] and smoothed_onsets[i] > smoothed_onsets[i - 1] and smoothed_onsets[i] >= smoothed_onsets[i + 1]:
            if (i - last_peak) >= min_dist_frames:
                peak_indices.append(i)
                last_peak = i
                
    beat_times = [round(idx * 0.020, 3) for idx in peak_indices]
    
    # Estimate rough BPM from inter-beat intervals
    bpm = 120.0
    if len(beat_times) >= 4:
        diffs = np.diff(beat_times)
        valid_diffs = diffs[(diffs >= 0.25) & (diffs <= 1.2)]
        if len(valid_diffs) > 0:
            median_interval = np.median(valid_diffs)
            bpm = round(60.0 / median_interval, 1)
            
    # Filter for strong downbeats (typically every 2nd or 4th beat or higher energy)
    downbeats = []
    for i, idx in enumerate(peak_indices):
        if i % 2 == 0 or smoothed_onsets[idx] > (local_mean[idx] + 1.5 * local_std):
            downbeats.append(round(idx * 0.020, 3))
            
    result = {
        "engine": "numpy_onset",
        "bpm": bpm,
        "beat_times": beat_times,
        "downbeats": downbeats,
        "count": len(beat_times),
        "duration": round(total_duration, 2),
        "source_file": os.path.abspath(audio_path),
    }
    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as cf:
            json.dump(result, cf, indent=2)
    return result

def snap_cuts_to_beats(segments, beat_times, tolerance_sec=0.28):
    """
    Snaps planned segment cut points to the nearest music beat or downbeat
    within tolerance_sec (default ~±16 frames at 60fps).
    Preserves contiguous timeline continuity: Start_n = End_{n-1}.
    """
    if not beat_times or not segments:
        return segments
        
    beats = np.array(beat_times)
    accumulated_end = 0.0
    
    for i, seg in enumerate(segments):
        raw_dur = seg.get("duration_sec", 3.0)
        target_et = accumulated_end + raw_dur
        
        # Don't snap the very last cut to keep exact target duration
        if i < len(segments) - 1:
            dist = np.abs(beats - target_et)
            min_idx = np.argmin(dist)
            closest_beat = beats[min_idx]
            
            if dist[min_idx] <= tolerance_sec:
                snapped_et = float(closest_beat)
                new_dur = round(snapped_et - accumulated_end, 3)
                # Guard against too-short cuts (<0.8s)
                if new_dur >= 0.8:
                    seg["start_sec"] = accumulated_end
                    seg["end_sec"] = snapped_et
                    seg["duration_sec"] = new_dur
                    seg["beat_snapped"] = True
                    accumulated_end = snapped_et
                    continue
                    
        seg["start_sec"] = accumulated_end
        seg["end_sec"] = round(accumulated_end + raw_dur, 3)
        seg["duration_sec"] = raw_dur
        seg["beat_snapped"] = False
        accumulated_end = seg["end_sec"]
        
    return segments

def extract_spoken_intervals_from_audio(vo_audio_path, min_silence_sec=0.35, energy_threshold=0.015):
    """
    Performs Voice Activity Detection (VAD) on a recorded voiceover audio file (e.g. voiceover.m4a or .wav)
    in pure NumPy. Returns sentence/clause boundaries: [{"start": 0.2, "end": 2.4, "text": ""}, ...].
    """
    sr = 22050
    audio, sr = decode_audio_to_numpy(vo_audio_path, sample_rate=sr)
    if audio is None or len(audio) == 0:
        return []
        
    hop_size = int(sr * 0.020)
    frame_len = int(sr * 0.040)
    num_frames = (len(audio) - frame_len) // hop_size
    
    shape = (num_frames, frame_len)
    strides = (audio.strides[0] * hop_size, audio.strides[0])
    frames = np.lib.stride_tricks.as_strided(audio, shape=shape, strides=strides)
    
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-9)
    is_speech = rms > energy_threshold
    
    # Group contiguous speech frames
    intervals = []
    in_speech = False
    start_frame = 0
    silence_frames_count = 0
    max_silence_frames = int(min_silence_sec / 0.020)
    
    for i, flag in enumerate(is_speech):
        if flag:
            if not in_speech:
                in_speech = True
                start_frame = i
            silence_frames_count = 0
        else:
            if in_speech:
                silence_frames_count += 1
                if silence_frames_count >= max_silence_frames:
                    end_frame = i - silence_frames_count
                    dur = (end_frame - start_frame) * 0.020
                    if dur >= 0.6:  # Minimum 600ms clause
                        intervals.append({
                            "start_sec": round(start_frame * 0.020, 3),
                            "end_sec": round(end_frame * 0.020, 3),
                            "duration_sec": round(dur, 3)
                        })
                    in_speech = False
                    
    if in_speech:
        dur = (len(is_speech) - start_frame) * 0.020
        if dur >= 0.6:
            intervals.append({
                "start_sec": round(start_frame * 0.020, 3),
                "end_sec": round(len(is_speech) * 0.020, 3),
                "duration_sec": round(dur, 3)
            })
            
    return intervals

def generate_ducking_volume_keyframes(segments, has_voiceover=True, fps=60.0):
    """
    Generates volume keyframe envelopes for Track A2 (Music):
    - When voiceover speaks: -18 dB
    - Visual breathing room (pauses): -4 dB
    - Music-only mode: constant 0 dB
    Returns list of {"frame": int, "gain_db": float, "timecode": str}
    """
    int_fps = int(round(fps))
    keyframes = []
    
    if not has_voiceover:
        return [{"frame": 0, "gain_db": 0.0}]
        
    current_frame = 0
    for seg in segments:
        dur_sec = seg.get("duration_sec", 3.0)
        dur_frames = int(round(dur_sec * int_fps))
        has_vo = bool(seg.get("voiceover_line") or seg.get("suggested_voiceover"))
        
        gain = -18.0 if has_vo else -4.0
        keyframes.append({
            "frame": current_frame,
            "gain_db": gain,
            "time_sec": round(current_frame / float(int_fps), 3)
        })
        current_frame += dur_frames
        
    return keyframes


def _parse_loudnorm_json(stderr_text):
    """Extracts the JSON measurement block emitted by FFmpeg `loudnorm=print_format=json`."""
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text or "", flags=re.DOTALL)
    if not matches:
        return None
    try:
        return json.loads(matches[-1])
    except Exception:
        return None


def _is_finite_db(val):
    try:
        f = float(val)
        return np.isfinite(f) and f > -99.0
    except (TypeError, ValueError):
        return False


def measure_integrated_lufs(audio_path, target_lufs=-16.0, true_peak=-1.5, lra=11.0):
    """
    Measures EBU R128 integrated loudness (LUFS), true peak (dBTP), LRA, and threshold
    via FFmpeg `loudnorm` pass 1. Returns dict or None on error.
    """
    if not audio_path or not os.path.isfile(audio_path):
        return None
    cmd = [
        FFMPEG_PATH, "-hide_banner", "-nostats",
        "-i", audio_path,
        "-af", f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:print_format=json",
        "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except Exception:
        return None
    parsed = _parse_loudnorm_json(proc.stderr)
    if not parsed:
        return None
    return {
        "input_i": parsed.get("input_i"),
        "input_tp": parsed.get("input_tp"),
        "input_lra": parsed.get("input_lra"),
        "input_thresh": parsed.get("input_thresh"),
        "target_offset": parsed.get("target_offset"),
        "lufs": round(float(parsed["input_i"]), 2) if _is_finite_db(parsed.get("input_i")) else None,
        "true_peak_db": round(float(parsed["input_tp"]), 2) if _is_finite_db(parsed.get("input_tp")) else None,
    }


def _probe_sample_rate(audio_path, default_sr=48000):
    ffprobe_bin = shutil.which("ffprobe") or "ffprobe"
    try:
        proc = subprocess.run(
            [ffprobe_bin, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", audio_path],
            capture_output=True, text=True, timeout=15,
        )
        sr = int((proc.stdout or "").strip().splitlines()[0])
        return sr if sr >= 8000 else default_sr
    except Exception:
        return default_sr


def normalize_audio_lufs(
    input_path,
    output_path=None,
    target_lufs=-16.0,
    true_peak=-1.5,
    lra=11.0,
    tolerance_lu=0.5,
):
    """
    Two-pass EBU R128 loudness normalization using FFmpeg `loudnorm`.
    Defaults to -16.0 LUFS / -1.5 dBTP (YouTube Shorts & Instagram Reels VO target).
    Safely skips silent clips or clips already within `tolerance_lu` of target.
    Supports safe atomic in-place overwrite when `output_path` is None or equals `input_path`.
    """
    if not input_path or not os.path.isfile(input_path):
        return {"status": "error", "message": f"Audio file not found: {input_path}"}

    in_abs = os.path.abspath(input_path)
    out_abs = os.path.abspath(output_path or input_path)
    in_place = (in_abs == out_abs)

    meas = measure_integrated_lufs(in_abs, target_lufs=target_lufs, true_peak=true_peak, lra=lra)
    if not meas or meas["lufs"] is None:
        return {
            "status": "skipped",
            "reason": "unmeasurable_or_silent",
            "input": in_abs,
            "output": out_abs,
            "lufs_before": None,
            "lufs_after": None,
        }

    delta_lu = float(target_lufs) - float(meas["lufs"])
    if abs(delta_lu) <= float(tolerance_lu):
        if not in_place:
            os.makedirs(os.path.dirname(out_abs), exist_ok=True)
            shutil.copy2(in_abs, out_abs)
        return {
            "status": "already_normalized",
            "input": in_abs,
            "output": out_abs,
            "lufs_before": meas["lufs"],
            "lufs_after": meas["lufs"],
            "gain_applied_lu": 0.0,
            "target_lufs": float(target_lufs),
        }

    sr = _probe_sample_rate(in_abs, default_sr=48000)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)
    ext = os.path.splitext(out_abs)[1] or ".wav"
    tmp_out = out_abs + f".lufs_tmp{ext}" if in_place else out_abs

    af_chain = (
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}"
        f":measured_I={meas['input_i']}:measured_TP={meas['input_tp']}"
        f":measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}"
        f":offset={meas['target_offset']}:linear=true:print_format=summary"
    )
    cmd = [
        FFMPEG_PATH, "-y", "-hide_banner", "-v", "error",
        "-i", in_abs,
        "-af", af_chain,
        "-ar", str(sr),
        tmp_out,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if proc.returncode != 0 or not os.path.isfile(tmp_out):
        if in_place and os.path.isfile(tmp_out):
            os.remove(tmp_out)
        return {
            "status": "error",
            "message": (proc.stderr or "FFmpeg loudnorm pass 2 failed.").strip(),
            "input": in_abs,
            "lufs_before": meas["lufs"],
        }

    if in_place:
        os.replace(tmp_out, out_abs)

    after = measure_integrated_lufs(out_abs, target_lufs=target_lufs, true_peak=true_peak, lra=lra)
    return {
        "status": "normalized",
        "input": in_abs,
        "output": out_abs,
        "lufs_before": meas["lufs"],
        "lufs_after": after["lufs"] if after else None,
        "true_peak_after_db": after["true_peak_db"] if after else None,
        "gain_applied_lu": round(delta_lu, 2),
        "target_lufs": float(target_lufs),
    }


def normalize_speaker_vo_levels(
    vo_editing_dir,
    target_lufs=-16.0,
    true_peak=-1.5,
    tolerance_lu=0.5,
):
    """
    Matches loudness across all per-cut voiceover clips (`VO_*_cut_*.wav`) in
    `vo_editing_dir` so Divya (Track A4) and Adarsha (Track A5) sit at the exact
    same perceived loudness in DaVinci Resolve Fairlight.
    """
    if not vo_editing_dir or not os.path.isdir(vo_editing_dir):
        return {"status": "skipped", "clips": []}

    clips = sorted(
        os.path.join(vo_editing_dir, f)
        for f in os.listdir(vo_editing_dir)
        if f.lower().startswith("vo") and "_cut_" in f.lower() and f.lower().endswith(".wav")
    )
    results = []
    for cpath in clips:
        r = normalize_audio_lufs(
            cpath,
            output_path=cpath,
            target_lufs=target_lufs,
            true_peak=true_peak,
            tolerance_lu=tolerance_lu,
        )
        results.append({
            "clip": os.path.basename(cpath),
            "status": r.get("status"),
            "lufs_before": r.get("lufs_before"),
            "lufs_after": r.get("lufs_after"),
            "gain_applied_lu": r.get("gain_applied_lu", 0.0),
        })

    normalized_count = sum(1 for r in results if r["status"] == "normalized")
    return {
        "status": "ok",
        "target_lufs": float(target_lufs),
        "clips_checked": len(results),
        "clips_normalized": normalized_count,
        "clips": results,
    }

