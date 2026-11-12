import os
import sys
import subprocess
import numpy as np
import re
import json

# Locate FFmpeg binary
try:
    from .config import FFMPEG_PATH
except ImportError:
    try:
        from herotake.config import FFMPEG_PATH
    except Exception:
        FFMPEG_PATH = "ffmpeg"

RESTART_KEYWORDS_HI = [
    r"\bruko\b", r"\bruki\b", r"\bphir se\b", r"\bdobara\b", r"\bcut\b",
    r"\bek minute\b", r"\bgalti\b", r"\bwait\b", r"\bshuru se\b", r"\bagain\b",
    r"\bnahi nahi\b", r"\bgalat\b", r"\brestart\b", r"\bcamera\b", r"\bhil gaya\b"
]

COMPLETION_KEYWORDS_HI = [
    r"\bho gaya\b", r"\bperfect\b", r"\bdone\b", r"\btheek hai\b", r"\bmast\b",
    r"\bsahi hai\b", r"\byeah\b", r"\bgreat\b", r"\bnice\b", r"\bdisha mil hi gayi\b"
]

def decode_audio_for_analysis(video_path, sample_rate=16000, max_duration_sec=120.0):
    """
    Streams audio from video into a 1D NumPy float32 array at 16kHz mono.
    Fast in-memory pipe, no intermediate files.
    """
    if not os.path.exists(video_path):
        return None, 0
        
    cmd = [
        FFMPEG_PATH,
        "-v", "error",
        "-t", str(max_duration_sec),
        "-i", video_path,
        "-f", "f32le",
        "-ac", "1",
        "-ar", str(sample_rate),
        "-"
    ]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        raw_bytes, _ = proc.communicate()
        if proc.returncode != 0 or not raw_bytes:
            return None, 0
        audio = np.frombuffer(raw_bytes, dtype=np.float32)
        return audio, sample_rate
    except Exception:
        return None, 0

def compute_acoustic_profile(audio, sample_rate=16000):
    """
    Computes key acoustic signals:
    - Overall RMS & Peak dBFS
    - Frame-level RMS energy envelope (20ms hops)
    - Speech intervals via adaptive VAD
    """
    if audio is None or len(audio) == 0:
        return {
            "has_signal": False,
            "mean_rms": 0.0,
            "peak_db": -99.0,
            "mean_db": -99.0,
            "has_voice_activity": False,
            "speech_intervals": []
        }
        
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2) + 1e-12))
    
    peak_db = 20.0 * np.log10(peak) if peak > 1e-5 else -99.0
    mean_db = 20.0 * np.log10(rms) if rms > 1e-5 else -99.0
    
    # 20ms frames
    hop_size = int(sample_rate * 0.020)
    frame_len = int(sample_rate * 0.040)
    num_frames = max(1, (len(audio) - frame_len) // hop_size)
    
    shape = (num_frames, frame_len)
    strides = (audio.strides[0] * hop_size, audio.strides[0])
    frames = np.lib.stride_tricks.as_strided(audio, shape=shape, strides=strides)
    
    frame_rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    
    # Noise floor estimate (15th percentile of energy)
    noise_floor = float(np.percentile(frame_rms, 15))
    adaptive_thresh = max(0.012, noise_floor * 2.8)
    
    is_active = frame_rms > adaptive_thresh
    
    # Detect voice activity intervals (minimum 280ms speech, 250ms silence tolerance)
    speech_intervals = []
    in_speech = False
    start_frame = 0
    silence_count = 0
    max_silence = int(0.250 / 0.020)
    
    for i, flag in enumerate(is_active):
        if flag:
            if not in_speech:
                in_speech = True
                start_frame = i
            silence_count = 0
        else:
            if in_speech:
                silence_count += 1
                if silence_count >= max_silence:
                    end_frame = i - silence_count
                    dur = (end_frame - start_frame) * 0.020
                    if dur >= 0.28: # Min speech burst
                        speech_intervals.append({
                            "start_sec": round(start_frame * 0.020, 2),
                            "end_sec": round(end_frame * 0.020, 2),
                            "duration_sec": round(dur, 2)
                        })
                    in_speech = False
                    
    if in_speech:
        dur = (len(is_active) - start_frame) * 0.020
        if dur >= 0.28:
            speech_intervals.append({
                "start_sec": round(start_frame * 0.020, 2),
                "end_sec": round(len(is_active) * 0.020, 2),
                "duration_sec": round(dur, 2)
            })
            
    total_speech_sec = sum(x["duration_sec"] for x in speech_intervals)
    clip_dur = len(audio) / float(sample_rate)
    speech_ratio = total_speech_sec / max(0.1, clip_dur)
    
    has_voice = bool(len(speech_intervals) > 0 and (total_speech_sec >= 0.8 or speech_ratio >= 0.15))
    
    return {
        "has_signal": True,
        "mean_rms": round(rms, 4),
        "mean_db": round(mean_db, 1),
        "peak_db": round(peak_db, 1),
        "speech_intervals": speech_intervals,
        "total_speech_sec": round(total_speech_sec, 2),
        "speech_ratio": round(speech_ratio, 2),
        "has_voice_activity": has_voice,
        "clip_duration_sec": round(clip_dur, 2)
    }

def classify_take_intent(acoustic, transcript=""):
    """
    Classifies take quality, intent, and usable time window.
    Never penalizes silent B-roll!
    """
    clip_dur = acoustic.get("clip_duration_sec", 0.0)
    intervals = acoustic.get("speech_intervals", [])
    has_voice = acoustic.get("has_voice_activity", False)
    
    # 1. Pure Visual B-Roll Case (No Voice)
    if not has_voice or len(intervals) == 0:
        return {
            "has_speech": False,
            "audio_type": "ambient_broll",
            "take_status": "pure_visual_broll",
            "confidence": 0.95,
            "usable_in_sec": 0.0,
            "usable_out_sec": round(clip_dur, 2),
            "transcript": "",
            "editorial_notes": "Pure visual B-roll asset. Zero speech detected. Preserve fully for Track V1; score governed 100% by visual aesthetics."
        }
        
    t_lower = transcript.lower().strip() if transcript else ""
    has_restart_keyword = any(re.search(kw, t_lower) for kw in RESTART_KEYWORDS_HI)
    
    first_int = intervals[0]
    last_int = intervals[-1]
    
    # Heuristic A: Restart / False Start detection
    has_acoustic_restart = False
    restart_split_time = 0.0
    if len(intervals) >= 2:
        gap = intervals[1]["start_sec"] - first_int["end_sec"]
        if first_int["duration_sec"] <= 3.5 and gap >= 1.0:
            has_acoustic_restart = True
            restart_split_time = intervals[1]["start_sec"]
            
    if has_restart_keyword or has_acoustic_restart:
        usable_in = round(restart_split_time if restart_split_time > 0 else (first_int["end_sec"] + 0.3), 2)
        usable_out = round(last_int["end_sec"] + 0.4, 2) if (clip_dur - last_int["end_sec"]) > 0.4 else round(clip_dur, 2)
        
        post_dur = usable_out - usable_in
        if post_dur >= 2.0:
            return {
                "has_speech": True,
                "audio_type": "dialogue_with_restart",
                "take_status": "hero_take_with_restart",
                "confidence": 0.90,
                "usable_in_sec": usable_in,
                "usable_out_sec": usable_out,
                "transcript": transcript,
                "editorial_notes": f"Detected restart/false start at beginning (0s - {usable_in:.1f}s). Hero delivery starts cleanly at {usable_in:.1f}s."
            }
            
    # Heuristic B: Aborted Take
    tail_silence = clip_dur - last_int["end_sec"]
    if (tail_silence >= 4.0 and acoustic["total_speech_sec"] < 3.0) or (len(intervals) == 1 and first_int["duration_sec"] < 1.8 and tail_silence >= 2.5):
        return {
            "has_speech": True,
            "audio_type": "aborted_take",
            "take_status": "aborted_take",
            "confidence": 0.85,
            "usable_in_sec": first_int["start_sec"],
            "usable_out_sec": last_int["end_sec"],
            "transcript": transcript,
            "editorial_notes": "Aborted or interrupted take. Speech stopped abruptly with significant trailing silence. Deprioritize for dialogue."
        }
        
    # Heuristic C: Ambient Reaction (Gasp, laugh, short exclamation)
    if acoustic["total_speech_sec"] <= 1.5 and len(intervals) == 1:
        return {
            "has_speech": True,
            "audio_type": "ambient_reaction",
            "take_status": "ambient_reaction",
            "confidence": 0.80,
            "usable_in_sec": max(0.0, first_int["start_sec"] - 0.2),
            "usable_out_sec": min(clip_dur, last_int["end_sec"] + 0.5),
            "transcript": transcript,
            "editorial_notes": "Brief vocal reaction or exclamation. Can be used as acoustic punctuation over visual B-roll."
        }
        
    # Heuristic D: Clean Hero Take
    usable_in = max(0.0, round(first_int["start_sec"] - 0.2, 2))
    usable_out = min(round(clip_dur, 2), round(last_int["end_sec"] + 0.3, 2))
    return {
        "has_speech": True,
        "audio_type": "spoken_dialogue",
        "take_status": "hero_take",
        "confidence": 0.95,
        "usable_in_sec": usable_in,
        "usable_out_sec": usable_out,
        "transcript": transcript,
        "editorial_notes": f"Clean sustained dialogue delivery ({first_int['start_sec']:.1f}s to {last_int['end_sec']:.1f}s). Recommended hero take."
    }

def scan_clip_audio_context(video_path, metadata=None):
    """
    Main entry point: Analyzes audio context, VAD, and take intent.
    Blazing fast: ~15-30ms per clip.
    """
    # 1. Quick stream check
    if metadata and not metadata.get("audio_channels"):
        return {
            "has_audio": False,
            "has_speech": False,
            "audio_type": "silent_video",
            "take_status": "pure_visual_broll",
            "confidence": 1.0,
            "usable_in_sec": 0.0,
            "usable_out_sec": metadata.get("duration", 0.0),
            "transcript": "",
            "editorial_notes": "No audio stream present. Pure visual B-roll asset."
        }
        
    # 2. Decode audio in-memory
    audio, sr = decode_audio_for_analysis(video_path)
    if audio is None or len(audio) == 0:
        return {
            "has_audio": False,
            "has_speech": False,
            "audio_type": "silent_video",
            "take_status": "pure_visual_broll",
            "confidence": 1.0,
            "usable_in_sec": 0.0,
            "usable_out_sec": 0.0,
            "transcript": "",
            "editorial_notes": "Failed to decode audio stream or file is silent."
        }
        
    # 3. Acoustic profiling
    acoustic = compute_acoustic_profile(audio, sample_rate=sr)
    
    # 4. Take Classification
    classification = classify_take_intent(acoustic, transcript="")
    
    result = {
        "filename": os.path.abspath(video_path),
        "basename": os.path.basename(video_path),
        "has_audio": True,
        "mean_dbfs": acoustic["mean_db"],
        "peak_dbfs": acoustic["peak_db"],
        "total_speech_sec": acoustic["total_speech_sec"],
        "speech_ratio": acoustic["speech_ratio"],
        "speech_intervals": acoustic["speech_intervals"],
        **classification
    }
    return result

def batch_scan_audio_context(clip_paths, max_workers=4):
    """
    Scalable multi-threaded batch scanner.
    Analyzes 20-50 clips in parallel across CPU cores.
    Returns: dict mapping filename -> audio_context
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    results = {}
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(scan_clip_audio_context, p): p for p in clip_paths
        }
        for fut in as_completed(future_map):
            p = future_map[fut]
            try:
                res = fut.result()
                results[os.path.abspath(p)] = res
            except Exception as e:
                results[os.path.abspath(p)] = {
                    "has_audio": False,
                    "has_speech": False,
                    "audio_type": "error",
                    "take_status": "pure_visual_broll",
                    "usable_in_sec": 0.0,
                    "usable_out_sec": 0.0,
                    "transcript": "",
                    "editorial_notes": f"Audio scan failed: {e}. Preserved as visual asset."
                }
    return results

