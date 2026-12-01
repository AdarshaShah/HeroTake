import os
import sys
import subprocess
import numpy as np

try:
    from .config import FFMPEG_PATH
except ImportError:
    try:
        from herotake.config import FFMPEG_PATH
    except Exception:
        FFMPEG_PATH = "ffmpeg"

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

def detect_music_beats_and_transients(audio_path, target_fps=60.0):
    """
    Detects musical beats, percussive transients, and downbeat timecodes from an audio track
    using standard signal processing (energy envelope + onset peak detection) in pure NumPy.
    Returns:
        dict: {
            "bpm": float,
            "beat_times": [float, ...], # Timestamps in seconds
            "downbeats": [float, ...],  # Strong bar downbeats
            "duration": float
        }
    """
    sr = 22050
    audio, sr = decode_audio_to_numpy(audio_path, sample_rate=sr)
    if audio is None or len(audio) == 0:
        return {"bpm": 120.0, "beat_times": [], "downbeats": [], "duration": 0.0}
        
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
            
    return {
        "bpm": bpm,
        "beat_times": beat_times,
        "downbeats": downbeats,
        "duration": round(total_duration, 2)
    }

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

