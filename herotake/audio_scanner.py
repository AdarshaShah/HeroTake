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

# B-Roll Spoken Discussion Tri-Vector Alignment Keywords
PRODUCTION_NOISE_KEYWORDS = [
    r"\bcamera\b", r"\brecord\b", r"\brecording\b", r"\bfocus\b", r"\bzoom\b",
    r"\bangle\b", r"\bframe\b", r"\bcut\b", r"\bruko\b", r"\bruki\b", r"\bwait\b",
    r"\bhold\b", r"\bek minute\b", r"\bshuru\b", r"\bagain\b", r"\bbattery\b",
    r"\bhil gaya\b", r"\bshake\b", r"\baudio\b", r"\bmic\b", r"\bcheck\b",
    r"\btesting\b", r"\bstart karo\b", r"\bband karo\b", r"\broko\b",
    r"\blens\b", r"\bdirty\b", r"\bgimbal\b", r"\btouch\b", r"\bchalu\b"
]

CANDID_REACTION_KEYWORDS = [
    r"\bhaha\b", r"\bhehe\b", r"\bwow\b", r"\bamazing\b", r"\bbeautiful\b",
    r"\blovel?y\b", r"\bkya baat\b", r"\bwah\b", r"\bdekho toh\b", r"\barre yaar\b",
    r"\bmast\b", r"\bso good\b", r"\byum\b", r"\bdelicious\b", r"\bso cute\b",
    r"\blook at that\b", r"\bomg\b", r"\boho\b", r"\bkya mast\b", r"\blaugh\b",
    r"\bkamaal\b", r"\bperfect\b", r"\byeah\b"
]

DIEGETIC_FOLEY_KEYWORDS = [
    r"\bchai\b", r"\bgaram\b", r"\bbhaiya\b", r"\bkitna\b", r"\bde do\b",
    r"\bplate\b", r"\bsir\b", r"\bmam\b", r"\bnamaste\b", r"\bchalo\b",
    r"\baao\b", r"\braste\b", r"\bticket\b", r"\bwelcome\b", r"\bprasad\b",
    r"\bmandir\b", r"\bmenu\b", r"\bbilkul\b", r"\baaiye\b"
]

def classify_broll_speech_intent(acoustic, transcript=""):
    """
    Directorial Classification of Spoken Audio in B-Roll clips:
    
    1. Type 1: Production Noise & Accidental Chatter (Mute Track A2, VO + Music drive)
       - Cameraman technical directions, 'is it recording?', breathing, gimbal handling rumble.
       - Action: MUTE Track A2 (-99.0 dB).
       
    2. Type 2: Environmental / Diegetic Dialogue (Keep as Texture on Track A2 at -15dB)
       - Vendor calls, crowd murmur, waiter explanations, temple chants.
       - Action: FOLEY TEXTURE on Track A2 dipped to -15.0 dB under Voiceover.
       
    3. Type 3: Spontaneous Banter & Organic Reactions (Feature on Track A2 at 0dB, L-Cut/J-Cut)
       - Spontaneous couple laughter, genuine reactions, candid chemistry while shooting B-roll.
       - Action: SPOTLIGHT L-CUT on Track A2 at 0.0 dB; pause/duck studio Voiceover on Track A1!
    """
    has_voice = acoustic.get("has_voice_activity", False)
    intervals = acoustic.get("speech_intervals", [])
    
    if not has_voice or len(intervals) == 0:
        return {
            "category": "pure_ambient",
            "audio_action": "ambient",
            "target_track": "A2",
            "recommended_volume_db": -99.0,
            "is_l_cut_candidate": False,
            "confidence": 0.95,
            "editorial_guidance": "Pure ambient B-roll: Zero voice interference. Visual aesthetics lead; Track A2 silent under VO."
        }
        
    t_lower = transcript.lower().strip() if transcript else ""
    has_candid_kw = any(re.search(kw, t_lower) for kw in CANDID_REACTION_KEYWORDS)
    has_prod_kw = any(re.search(kw, t_lower) for kw in PRODUCTION_NOISE_KEYWORDS)
    has_diegetic_kw = any(re.search(kw, t_lower) for kw in DIEGETIC_FOLEY_KEYWORDS)
    
    mean_db = acoustic.get("mean_db", -99.0)
    peak_db = acoustic.get("peak_db", -99.0)
    snr_db = peak_db - mean_db
    total_speech = acoustic.get("total_speech_sec", 0.0)
    
    # Check Type 3: Candid Banter / L-Cut first (Highest retention value)
    # Triggered by reaction keywords, short punchy bursts (<= 2.8s), high dynamic headroom, or laughter
    if has_candid_kw or (total_speech <= 2.8 and snr_db >= 14.0 and not has_prod_kw):
        return {
            "category": "candid_reaction",
            "audio_action": "spotlight_lcut",
            "target_track": "A2",
            "recommended_volume_db": 0.0,
            "is_l_cut_candidate": True,
            "confidence": 0.90 if has_candid_kw else 0.80,
            "editorial_guidance": "Type 3 Candid Gold: Spontaneous reaction/couple banter. Spotlight on Track A2 (0dB); pause/duck studio Voiceover (A1) to feature real-time chemistry."
        }
        
    # Check Type 1: Production Noise / Technical Chatter
    # Triggered by technical camera keywords, very low SNR (muffled handling noise), or clipping distortion
    if has_prod_kw or (snr_db < 9.0 and not has_diegetic_kw):
        return {
            "category": "production_noise",
            "audio_action": "mute",
            "target_track": "A2",
            "recommended_volume_db": -99.0,
            "is_l_cut_candidate": False,
            "confidence": 0.92 if has_prod_kw else 0.75,
            "editorial_guidance": "Type 1 Production Noise: Off-camera chatter / camera handling rumble. Mute Track A2 completely; let Voiceover (A1) and Music (A3) drive."
        }
        
    # Check Type 2: Environmental / Diegetic Dialogue
    # Triggered by vendor/foley keywords or moderate SNR ambient background speech
    return {
        "category": "diegetic_foley",
        "audio_action": "foley_texture",
        "target_track": "A2",
        "recommended_volume_db": -15.0,
        "is_l_cut_candidate": False,
        "confidence": 0.85 if has_diegetic_kw else 0.75,
        "editorial_guidance": "Type 2 Diegetic Atmosphere: Environmental/background speech. Dip Track A2 to -15dB under Voiceover to provide sensory location texture."
    }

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

def compute_acoustic_vector(acoustic, classification):
    """
    Computes an acoustic feature vector for multi-vector shot scoring.
    AUDIO IS AN INFORMATIVE VECTOR, NOT THE DECISION FACTOR OR VETO.
    
    Acoustic Vector features:
    - acoustic_score (0-100): Balanced acoustic quality. Pure ambient/silence receives
      a strong neutral score (80-85) so visual beauty is NEVER penalized.
    - speech_clarity (0-100): Metric of speech SNR and energy distribution.
    - reaction_boost (0-15): Bonus for spontaneous laughter, enthusiasm, or Foley clinks.
    - broll_audio_category: Tri-Vector classification (production_noise / diegetic_foley / candid_reaction / pure_ambient)
    - audio_action: Directorial track action (mute / foley_texture / spotlight_lcut / ambient)
    """
    broll_intent = classification.get("broll_speech_alignment") or classify_broll_speech_intent(acoustic, classification.get("transcript", ""))

    if not acoustic.get("has_signal", False):
        return {
            "acoustic_score": 82.0,
            "speech_clarity": 0.0,
            "reaction_boost": 0.0,
            "snr_db": 0.0,
            "is_pure_visual": True,
            "broll_audio_category": broll_intent.get("category", "pure_ambient"),
            "audio_action": broll_intent.get("audio_action", "ambient"),
            "recommended_volume_db": broll_intent.get("recommended_volume_db", -99.0),
            "target_track": broll_intent.get("target_track", "A2"),
            "is_l_cut_candidate": broll_intent.get("is_l_cut_candidate", False),
            "editorial_guidance": broll_intent.get("editorial_guidance", "")
        }
        
    mean_db = acoustic.get("mean_db", -99.0)
    peak_db = acoustic.get("peak_db", -99.0)
    has_voice = acoustic.get("has_voice_activity", False)
    total_speech = acoustic.get("total_speech_sec", 0.0)
    
    # Base score for clean audio environment
    # Clipping penalty (> -0.5 dBFS) or extreme low noise
    is_clipping = peak_db > -0.5
    is_severely_quiet = peak_db < -45.0
    
    base_score = 82.0
    if is_clipping:
        base_score -= 15.0
    elif is_severely_quiet:
        base_score -= 5.0
    else:
        base_score += 3.0 # Clean dynamic headroom
        
    reaction_boost = 0.0
    speech_clarity = 0.0
    
    if has_voice:
        speech_ratio = acoustic.get("speech_ratio", 0.0)
        speech_clarity = min(95.0, max(50.0, 70.0 + (speech_ratio * 30.0)))
        if classification.get("audio_type") == "ambient_reaction" or broll_intent.get("category") == "candid_reaction":
            reaction_boost = 10.0 # High viral chemistry boost
        elif classification.get("take_status") == "spoken_dialogue":
            reaction_boost = 5.0
        elif broll_intent.get("category") == "diegetic_foley":
            reaction_boost = 4.0 # Atmospheric realism bonus
            
    final_score = min(100.0, max(40.0, base_score + reaction_boost))
    
    return {
        "acoustic_score": round(final_score, 1),
        "speech_clarity": round(speech_clarity, 1),
        "reaction_boost": round(reaction_boost, 1),
        "snr_db": round(peak_db - mean_db, 1),
        "is_pure_visual": not has_voice,
        "broll_audio_category": broll_intent.get("category", "pure_ambient"),
        "audio_action": broll_intent.get("audio_action", "ambient"),
        "recommended_volume_db": broll_intent.get("recommended_volume_db", -99.0),
        "target_track": broll_intent.get("target_track", "A2"),
        "is_l_cut_candidate": broll_intent.get("is_l_cut_candidate", False),
        "editorial_guidance": broll_intent.get("editorial_guidance", "")
    }

def classify_take_intent(acoustic, transcript=""):
    """
    Classifies acoustic context and usable time windows as a feature vector.
    
    CRITICAL MULTI-VECTOR LAW:
    Audio is NOT the decision factor or veto. Visual aesthetics, framing,
    and motion lead the cut. Silence or absence of speech is NEVER penalized,
    and trailing silence is NEVER classified as an 'aborted take'.
    """
    clip_dur = acoustic.get("clip_duration_sec", 0.0)
    intervals = acoustic.get("speech_intervals", [])
    has_voice = acoustic.get("has_voice_activity", False)
    broll_speech_alignment = classify_broll_speech_intent(acoustic, transcript=transcript)
    
    # 1. Pure Visual B-Roll Case (No Voice / Ambient Sound)
    if not has_voice or len(intervals) == 0:
        return {
            "has_speech": False,
            "audio_type": "ambient_broll",
            "take_status": "pure_visual_broll",
            "confidence": 0.95,
            "usable_in_sec": 0.0,
            "usable_out_sec": round(clip_dur, 2),
            "transcript": "",
            "acoustic_score": 82.0,
            "broll_speech_alignment": broll_speech_alignment,
            "editorial_notes": "Acoustic vector: Pure ambient texture. Zero vocal interference. Fully eligible for hero visual placement; scored primarily by visual aesthetics."
        }
        
    t_lower = transcript.lower().strip() if transcript else ""
    has_restart_keyword = any(re.search(kw, t_lower) for kw in RESTART_KEYWORDS_HI)
    
    first_int = intervals[0]
    last_int = intervals[-1]
    
    # Heuristic A: Restart / False Start detection (e.g. stammer at start)
    has_acoustic_restart = False
    restart_split_time = 0.0
    if len(intervals) >= 2:
        gap = intervals[1]["start_sec"] - first_int["end_sec"]
        if first_int["duration_sec"] <= 3.5 and gap >= 1.0:
            has_acoustic_restart = True
            restart_split_time = intervals[1]["start_sec"]
            
    if has_restart_keyword or has_acoustic_restart:
        usable_in = round(restart_split_time if restart_split_time > 0 else (first_int["end_sec"] + 0.3), 2)
        # Preserve full visual tail to let visual peak or motion conclude naturally
        usable_out = round(clip_dur, 2)
        
        return {
            "has_speech": True,
            "audio_type": "dialogue_with_restart",
            "take_status": "hero_take_with_restart",
            "confidence": 0.90,
            "usable_in_sec": usable_in,
            "usable_out_sec": usable_out,
            "transcript": transcript,
            "acoustic_score": 84.0,
            "broll_speech_alignment": broll_speech_alignment,
            "editorial_notes": f"Detected restart/false start at beginning (0s - {usable_in:.1f}s). Clean delivery and full visual action continue from {usable_in:.1f}s onwards."
        }
        
    # Heuristic B: Dialogue transitioning to visual action (formerly misclassified as 'aborted take')
    # When speech finishes before clip end, preserve the entire visual tail for B-roll / reactions!
    tail_silence = clip_dur - last_int["end_sec"]
    if tail_silence >= 2.5:
        return {
            "has_speech": True,
            "audio_type": "dialogue_to_visual_action",
            "take_status": "dialogue_to_visual_action",
            "confidence": 0.90,
            "usable_in_sec": max(0.0, round(first_int["start_sec"] - 0.2, 2)),
            "usable_out_sec": round(clip_dur, 2), # Full visual tail preserved!
            "transcript": transcript,
            "acoustic_score": 86.0,
            "broll_speech_alignment": broll_speech_alignment,
            "editorial_notes": f"Dialogue delivery ({first_int['start_sec']:.1f}s-{last_int['end_sec']:.1f}s) followed by {tail_silence:.1f}s of visual action. Full visual window preserved for multi-vector scoring."
        }
        
    # Heuristic C: Ambient Reaction (Gasp, laugh, short exclamation)
    if acoustic["total_speech_sec"] <= 1.5 and len(intervals) == 1:
        return {
            "has_speech": True,
            "audio_type": "ambient_reaction",
            "take_status": "ambient_reaction",
            "confidence": 0.85,
            "usable_in_sec": 0.0,
            "usable_out_sec": round(clip_dur, 2),
            "transcript": transcript,
            "acoustic_score": 90.0, # High boost for authentic reaction!
            "broll_speech_alignment": broll_speech_alignment,
            "editorial_notes": "Acoustic vector: Authentic spontaneous vocal reaction/laughter. High viral retention value; visual window preserved."
        }
        
    # Heuristic D: Clean Sustained Spoken Dialogue
    usable_in = max(0.0, round(first_int["start_sec"] - 0.2, 2))
    usable_out = round(clip_dur, 2) # Do not prematurely cut off visual reaction at tail
    return {
        "has_speech": True,
        "audio_type": "spoken_dialogue",
        "take_status": "spoken_dialogue",
        "confidence": 0.95,
        "usable_in_sec": usable_in,
        "usable_out_sec": usable_out,
        "transcript": transcript,
        "acoustic_score": 88.0,
        "broll_speech_alignment": broll_speech_alignment,
        "editorial_notes": f"Clean sustained dialogue delivery ({first_int['start_sec']:.1f}s to {last_int['end_sec']:.1f}s) with full visual context."
    }

def scan_clip_audio_context(video_path, metadata=None):
    """
    Main entry point: Analyzes audio context as an informative feature vector.
    Blazing fast: ~15-30ms per clip.
    Includes Tri-Vector B-roll Spoken Audio Alignment:
    - Type 1: Production Noise -> Mute Track A2
    - Type 2: Diegetic Foley -> -15dB on Track A2
    - Type 3: Candid Banter -> 0dB on Track A2 (L-Cut candidate, pause studio VO)
    """
    # 1. Quick stream check
    if metadata and not metadata.get("audio_channels"):
        broll_intent = {
            "category": "pure_ambient",
            "audio_action": "ambient",
            "target_track": "A2",
            "recommended_volume_db": -99.0,
            "is_l_cut_candidate": False,
            "confidence": 1.0,
            "editorial_guidance": "No audio stream present. Pure visual B-roll asset evaluated 100% on visual aesthetics."
        }
        return {
            "has_audio": False,
            "has_speech": False,
            "audio_type": "silent_video",
            "take_status": "pure_visual_broll",
            "confidence": 1.0,
            "usable_in_sec": 0.0,
            "usable_out_sec": metadata.get("duration", 0.0),
            "transcript": "",
            "acoustic_score": 82.0,
            "broll_speech_alignment": broll_intent,
            "broll_speech_intent": broll_intent,
            "acoustic_vector": {
                "acoustic_score": 82.0,
                "speech_clarity": 0.0,
                "reaction_boost": 0.0,
                "snr_db": 0.0,
                "is_pure_visual": True,
                "broll_audio_category": "pure_ambient",
                "audio_action": "ambient",
                "recommended_volume_db": -99.0,
                "target_track": "A2",
                "is_l_cut_candidate": False,
                "editorial_guidance": broll_intent["editorial_guidance"]
            },
            "editorial_notes": "No audio stream present. Pure visual B-roll asset evaluated 100% on visual aesthetics."
        }
        
    # 2. Decode audio in-memory
    audio, sr = decode_audio_for_analysis(video_path)
    if audio is None or len(audio) == 0:
        broll_intent = {
            "category": "pure_ambient",
            "audio_action": "ambient",
            "target_track": "A2",
            "recommended_volume_db": -99.0,
            "is_l_cut_candidate": False,
            "confidence": 1.0,
            "editorial_guidance": "Audio stream silent or decoded as pure ambient. Preserved fully as visual asset."
        }
        return {
            "has_audio": False,
            "has_speech": False,
            "audio_type": "silent_video",
            "take_status": "pure_visual_broll",
            "confidence": 1.0,
            "usable_in_sec": 0.0,
            "usable_out_sec": 0.0,
            "transcript": "",
            "acoustic_score": 80.0,
            "broll_speech_alignment": broll_intent,
            "broll_speech_intent": broll_intent,
            "acoustic_vector": {
                "acoustic_score": 80.0,
                "speech_clarity": 0.0,
                "reaction_boost": 0.0,
                "snr_db": 0.0,
                "is_pure_visual": True,
                "broll_audio_category": "pure_ambient",
                "audio_action": "ambient",
                "recommended_volume_db": -99.0,
                "target_track": "A2",
                "is_l_cut_candidate": False,
                "editorial_guidance": broll_intent["editorial_guidance"]
            },
            "editorial_notes": "Audio stream silent or decoded as pure ambient. Preserved fully as visual asset."
        }
        
    # 3. Acoustic profiling
    acoustic = compute_acoustic_profile(audio, sample_rate=sr)
    
    # 4. Take Intent & B-Roll Speech Classification
    classification = classify_take_intent(acoustic, transcript="")
    broll_intent = classification.get("broll_speech_alignment") or classify_broll_speech_intent(acoustic, transcript="")
    
    # 5. Acoustic Feature Vector
    acoustic_vec = compute_acoustic_vector(acoustic, classification)
    
    # Attach technical telemetry & acoustic vector
    result = {
        "filename": os.path.abspath(video_path),
        "basename": os.path.basename(video_path),
        "has_audio": True,
        "mean_dbfs": acoustic["mean_db"],
        "peak_dbfs": acoustic["peak_db"],
        "total_speech_sec": acoustic["total_speech_sec"],
        "speech_ratio": acoustic["speech_ratio"],
        "speech_intervals": acoustic["speech_intervals"],
        "broll_speech_intent": broll_intent,
        "acoustic_vector": acoustic_vec,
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

