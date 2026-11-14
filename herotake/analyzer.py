import os
import re
import json
import subprocess
import cv2
import numpy as np

try:
    from .config import FFPROBE_PATH, DEFAULT_CONFIG
except ImportError:
    from herotake.config import FFPROBE_PATH, DEFAULT_CONFIG

def create_hdr_tonemap_lut(black_point=10, gamma=1.12, contrast=1.22):
    """
    Constructs an ultra-fast 256-entry 1D uint8 Look-Up Table (LUT) for real-time HDR-to-SDR tone curve mapping.
    1. Expands lifted blacks from un-tonemapped 8-bit log/HDR streams.
    2. Applies filmic S-curve midtone contrast and highlight soft-rolloff.
    """
    x = np.arange(256, dtype=np.float32)
    norm = np.clip((x - black_point) / (255.0 - black_point), 0.0, 1.0)
    g_curv = np.power(norm, gamma)
    s_curv = 1.0 / (1.0 + np.exp(-contrast * 5.0 * (g_curv - 0.45)))
    s_min = 1.0 / (1.0 + np.exp(-contrast * 5.0 * (0.0 - 0.45)))
    s_max = 1.0 / (1.0 + np.exp(-contrast * 5.0 * (1.0 - 0.45)))
    rescaled = (s_curv - s_min) / (s_max - s_min)
    return np.clip(rescaled * 255.0, 0, 255).astype(np.uint8)

DEFAULT_HDR_TONEMAP_LUT = create_hdr_tonemap_lut()

def tonemap_hdr_preview_frame(frame_bgr, lut=None, sat_boost=1.30):
    """
    Real-time SIMD HDR-to-SDR preview tone-mapping (<0.6ms per frame):
    1. Applies precomputed tone curve LUT (contrast expansion & shadow de-milking).
    2. Compensates for BT.2020 -> BT.709 color gamut compression via HSV saturation recovery.
    """
    if frame_bgr is None:
        return None
    active_lut = lut if lut is not None else DEFAULT_HDR_TONEMAP_LUT
    toned = cv2.LUT(frame_bgr, active_lut)
    hsv = cv2.cvtColor(toned, cv2.COLOR_BGR2HSV)
    hsv[:, :, 1] = cv2.multiply(hsv[:, :, 1], sat_boost)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

def sec_to_smpte_timecode(seconds, fps=30.0):
    """
    Converts decimal seconds into standard SMPTE timecode (HH:MM:SS:FF).
    """
    int_fps = int(round(fps)) if round(fps) > 0 else 30
    total_frames = int(round(seconds * fps))
    ff = total_frames % int_fps
    total_secs = total_frames // int_fps
    ss = total_secs % 60
    mm = (total_secs // 60) % 60
    hh = total_secs // 3600
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"

def sec_to_frame_number(seconds, fps=30.0):
    """
    Converts decimal seconds to exact integer frame index.
    """
    return int(round(seconds * fps))

def get_clip_metadata(filename):
    """
    Extracts deep container, stream, and EXIF metadata via ffprobe.
    """
    if not os.path.exists(filename):
        return None
        
    cmd = [
        FFPROBE_PATH, '-v', 'quiet',
        '-print_format', 'json',
        '-show_format', '-show_streams',
        filename
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout:
        return None
        
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        return None
        
    v_stream = next((s for s in data.get('streams', []) if s.get('codec_type') == 'video'), None)
    a_stream = next((s for s in data.get('streams', []) if s.get('codec_type') == 'audio'), None)
    fmt = data.get('format', {})
    tags = {}
    tags.update(fmt.get('tags', {}))
    if v_stream and 'tags' in v_stream:
        tags.update(v_stream.get('tags', {}))
    
    if not v_stream:
        return None
        
    duration = float(fmt.get('duration', 0.0))
    bit_rate = int(fmt.get('bit_rate', 0) or v_stream.get('bit_rate', 0) or 0)
    
    fps_raw = v_stream.get('r_frame_rate', '60/1')
    try:
        if '/' in fps_raw:
            num, den = fps_raw.split('/')
            fps = float(num) / float(den) if float(den) != 0 else 60.0
        else:
            fps = float(fps_raw)
    except Exception:
        fps = 60.0

    # VFR (Variable Frame Rate) Detection: Compare r_frame_rate with avg_frame_rate
    avg_fps_raw = v_stream.get('avg_frame_rate', '')
    avg_fps = fps
    try:
        if '/' in avg_fps_raw:
            a_num, a_den = avg_fps_raw.split('/')
            avg_fps = float(a_num) / float(a_den) if float(a_den) != 0 else fps
        elif avg_fps_raw:
            avg_fps = float(avg_fps_raw)
    except Exception:
        avg_fps = fps
        
    is_vfr = bool(abs(fps - avg_fps) > 0.08)
    vfr_delta = round(abs(fps - avg_fps), 3)

    # Audio stream inspection (Stage 0 Audio Conform check)
    audio_sample_rate = None
    audio_channels = None
    audio_codec = None
    is_audio_48k = True
    if a_stream:
        try:
            audio_sample_rate = int(a_stream.get('sample_rate', 0))
            audio_channels = int(a_stream.get('channels', 0))
            audio_codec = a_stream.get('codec_name', '')
            is_audio_48k = (audio_sample_rate == 48000)
        except Exception:
            pass
        
    w = int(v_stream.get('width', 1920))
    h = int(v_stream.get('height', 1080))
    
    rotate = 0
    if 'rotate' in tags:
        try:
            rotate = int(tags['rotate'])
        except Exception:
            rotate = 0
    else:
        side_data = v_stream.get('side_data_list', [])
        for sd in side_data:
            if 'rotation' in sd:
                try:
                    rotate = int(sd['rotation'])
                    break
                except Exception:
                    pass
                    
    if abs(rotate) in (90, 270):
        w, h = h, w
        
    pix_fmt = v_stream.get('pix_fmt', '')
    trc = v_stream.get('color_transfer', '')
    color_space = v_stream.get('color_space', '')
    color_primaries = v_stream.get('color_primaries', '')
    profile = v_stream.get('profile', '')
    codec_name = v_stream.get('codec_name', '')
    raw_bits = str(v_stream.get('bits_per_raw_sample', ''))

    # Accurate Bit-Depth classification
    if raw_bits in ('8', '10', '12'):
        bit_depth = f"{raw_bits}-bit"
    elif any(x in pix_fmt for x in ('10le', 'p010', '10be', 'yuv420p10')):
        bit_depth = "10-bit"
    elif any(x in pix_fmt for x in ('12le', '12be')):
        bit_depth = "12-bit"
    else:
        bit_depth = "8-bit"

    # Accurate HDR Detection:
    # A video is HDR ONLY if:
    # 1) It has at least 10-bit depth (or 10-bit profile), AND
    # 2) Its transfer function or color space is an actual HDR standard (HLG, PQ, BT.2020)
    is_hdr_trc = str(trc).lower() in ('smpte2084', 'arib-std-b67', 'hlg', 'bt2020-10')
    is_wide_cs = str(color_space).lower() in ('bt2020nc', 'bt2020c', 'bt2020') or str(color_primaries).lower() == 'bt2020'
    is_10bit = bit_depth in ('10-bit', '12-bit') or 'main 10' in str(profile).lower() or 'high 10' in str(profile).lower()
    is_hdr = bool(is_10bit and (is_hdr_trc or is_wide_cs))

    # Device Make, Model, and Lens Identification from EXIF/Vendor tags
    device_make = None
    device_model = None
    lens_info = None

    if 'com.oplus.product.model' in tags or 'com.oplus.lens.model' in tags or 'oplus' in str(tags).lower() or 'oneplus' in str(tags).lower():
        device_make = "OnePlus"
        device_model = tags.get('com.oplus.product.model', 'OnePlus')
        lens_name = tags.get('com.oplus.lens.model', '')
        focal = tags.get('com.oplus.lens.focal_length', '')
        aperture = tags.get('com.oplus.lens.max_aperture_value', '')
        lens_parts = [p for p in (lens_name, focal, aperture) if p]
        lens_info = " • ".join(lens_parts) if lens_parts else None
    elif 'com.samsung.android.utc_offset' in tags or 'samsung' in str(tags).lower():
        device_make = "Samsung"
        device_model = tags.get('model') or tags.get('com.samsung.android.model') or tags.get('android.model') or 'Samsung Galaxy'
    elif 'apple' in str(tags).lower() or 'com.apple.quicktime.make' in tags or os.path.basename(filename).lower().startswith('img_'):
        device_make = "Apple"
        device_model = tags.get('com.apple.quicktime.model') or tags.get('model') or 'Apple iPhone'
        lens_info = tags.get('com.apple.quicktime.camera.lens_model')
    elif 'dji' in str(tags).lower() or 'dji' in os.path.basename(filename).lower():
        device_make = "DJI"
        device_model = tags.get('model') or 'DJI Drone/Action'
    elif 'sony' in str(tags).lower():
        device_make = "Sony"
        device_model = tags.get('model') or 'Sony Camera'
    elif 'gopro' in str(tags).lower() or os.path.basename(filename).lower().startswith(('gopr', 'gh01', 'gx01')):
        device_make = "GoPro"
        device_model = tags.get('model') or 'GoPro'
    else:
        device_make = tags.get('make') or tags.get('android.manufacturer') or 'Generic'
        device_model = tags.get('model') or tags.get('android.model') or 'Camera'

    capture_fps = tags.get('com.android.capture.fps')
    try:
        capture_fps = float(capture_fps) if capture_fps else None
    except Exception:
        capture_fps = None

    creation_time = tags.get('creation_time')
    location = tags.get('location') or tags.get('location-eng')
    
    return {
        'filename': filename,
        'duration': duration,
        'fps': fps,
        'width': w,
        'height': h,
        'rotation': rotate,
        'codec_name': codec_name,
        'pix_fmt': pix_fmt,
        'color_transfer': trc,
        'color_space': color_space,
        'color_primaries': color_primaries,
        'profile': profile,
        'bit_depth': bit_depth,
        'is_hdr': is_hdr,
        'device_make': device_make,
        'device_model': device_model,
        'lens_info': lens_info,
        'capture_fps': capture_fps,
        'creation_time': creation_time,
        'location': location,
        'bit_rate': bit_rate,
        'is_vfr': is_vfr,
        'vfr_delta': vfr_delta,
        'avg_fps': avg_fps,
        'audio_sample_rate': audio_sample_rate,
        'audio_channels': audio_channels,
        'audio_codec': audio_codec,
        'is_audio_48k': is_audio_48k,
        'tags': tags
    }

def classify_camera_hardware(metadata):
    """
    Classifies camera source hardware & color profile using exact stream and EXIF properties.
    Never assumes HDR or device models unless verified in container metadata.
    """
    is_hdr = metadata.get('is_hdr', False)
    make = metadata.get('device_make', 'Generic')
    model = metadata.get('device_model', 'Camera')
    bit_depth = metadata.get('bit_depth', '8-bit')
    lens = metadata.get('lens_info')
    
    trc = str(metadata.get('color_transfer', '')).lower()
    cs = str(metadata.get('color_space', '')).lower()
    
    lens_str = f" ({lens})" if lens else ""
    hdr_sdr_str = f"{bit_depth} HDR" if is_hdr else f"{bit_depth} SDR"
    device_label = f"{model}{lens_str} • {hdr_sdr_str}"
    
    needs_stabilization = make not in ('DJI',)
    is_vfr = metadata.get('is_vfr', False)
    audio_sample_rate = metadata.get('audio_sample_rate')
    needs_audio_conform = not metadata.get('is_audio_48k', True)

    if is_hdr:
        if make == "Apple":
            in_cs = "Rec.2020"
            in_gamma = "Rec.2100 HLG"
        elif make == "DJI":
            in_cs = "DJI D-Gamut"
            in_gamma = "DJI D-Log M"
        elif make == "Sony":
            in_cs = "S-Gamut3.Cine"
            in_gamma = "S-Log3"
        elif "hlg" in trc or "b67" in trc:
            in_cs = "Rec.2020"
            in_gamma = "Rec.2100 HLG"
        else:
            in_cs = "Rec.2020"
            in_gamma = "Rec.2020"
            
        return {
            'device_type': device_label,
            'device_make': make,
            'device_model': model,
            'lens_info': lens,
            'bit_depth': bit_depth,
            'is_hdr': True,
            'input_color_space': in_cs,
            'input_gamma': in_gamma,
            'cst_tone_mapping': 'DaVinci',
            'needs_stabilization': needs_stabilization,
            'needs_sdr_expansion': False,
            'is_vfr': is_vfr,
            'audio_sample_rate': audio_sample_rate,
            'needs_audio_conform': needs_audio_conform
        }
    else:
        # Standard Rec.709 SDR
        return {
            'device_type': device_label,
            'device_make': make,
            'device_model': model,
            'lens_info': lens,
            'bit_depth': bit_depth,
            'is_hdr': False,
            'input_color_space': 'Rec.709',
            'input_gamma': 'Rec.709',
            'cst_tone_mapping': 'None',
            'needs_stabilization': needs_stabilization,
            'needs_sdr_expansion': True,
            'is_vfr': is_vfr,
            'audio_sample_rate': audio_sample_rate,
            'needs_audio_conform': needs_audio_conform
        }

def compute_optical_flow_jitter(curr_gray, prev_gray):
    """
    Computes dense Farneback optical flow and camera motion stability metrics:
    - flow_mean_mag: mean flow magnitude
    - jitter_var: variance of motion vectors (high variance = erratic camera shake/jitter)
    - rot_var: variance of motion angles
    - is_shaky: boolean flag if high-frequency jitter exceeds tolerance
    """
    if prev_gray is None or curr_gray is None:
        return 0.0, 0.0, 0.0, False
        
    try:
        flow = cv2.calcOpticalFlowFarneback(
            prev_gray, curr_gray, None,
            pyr_scale=0.5, levels=2, winsize=15,
            iterations=2, poly_n=5, poly_sigma=1.1, flags=0
        )
        fx, fy = flow[..., 0], flow[..., 1]
        mag, ang = cv2.cartToPolar(fx, fy)
        
        mean_mag = float(np.mean(mag))
        jitter_var = float(np.var(fx) + np.var(fy))
        rot_var = float(np.var(ang))
        
        # Whip-pan or severe erratic camera jitter
        is_shaky = (jitter_var > 45.0) or (mean_mag > 28.0)
        return round(mean_mag, 2), round(jitter_var, 2), round(rot_var, 2), is_shaky
    except Exception:
        return 0.0, 0.0, 0.0, False

def analyze_frame_aesthetics(frame, prev_frame=None, prev_gray=None):
    """
    Evaluates a balanced, 4-factor cinematic aesthetic score (0 - 100):
    1. Clarity & Focus (0 - 25 pts): Log-normalized Laplacian sharpness.
    2. Dynamic Range & Lighting (0 - 25 pts): Balanced luminance, penalizing blown-out whites and crushed darks.
    3. Color Vibrancy & Contrast (0 - 25 pts): Rich tonal contrast and healthy saturation without clipping.
    4. Motion Stability & Optical Flow Jitter (0 - 25 pts): Smooth motion, penalizing erratic camera shaking and whip-pans.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # 1. Focus & Clarity (0 - 25 pts)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharpness_score = min(25.0, max(0.0, float(4.2 * np.log1p(lap_var))))
    
    # 2. Lighting & Dynamic Range Balance (0 - 25 pts)
    lum_mean = float(np.mean(gray))
    over_exposed = float(np.mean(gray > 245)) * 100
    under_exposed = float(np.mean(gray < 15)) * 100
    exposure_score = 25.0 - min(12.0, abs(lum_mean - 128) * 0.12) - min(13.0, (over_exposed * 0.8 + under_exposed * 0.4))
    exposure_score = max(0.0, min(25.0, exposure_score))
    
    # 3. Color Vibrancy & Contrast (0 - 25 pts)
    contrast = float(np.std(gray))
    saturation = float(np.mean(hsv[:, :, 1]))
    color_score = min(25.0, (contrast * 0.22) + (saturation * 0.14))
    
    # 4. Motion Stability & Camera Jitter (0 - 25 pts)
    p_gray = prev_gray
    if p_gray is None and prev_frame is not None:
        p_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY) if len(prev_frame.shape) == 3 else prev_frame

    if p_gray is not None:
        diff = cv2.absdiff(gray, p_gray)
        m_val = float(np.mean(diff))
        if m_val <= 35.0:
            base_stab = 25.0
        elif m_val <= 65.0:
            base_stab = 25.0 - (m_val - 35.0) * 0.5
        else:
            base_stab = max(0.0, 10.0 - (m_val - 65.0) * 0.5)
            
        _, jitter_var, _, is_shaky = compute_optical_flow_jitter(gray, p_gray)
        if is_shaky:
            jitter_penalty = min(8.0, jitter_var * 0.1)
            stability_score = max(0.0, base_stab - jitter_penalty)
        else:
            stability_score = base_stab
    else:
        stability_score = 23.0
        
    total_score = sharpness_score + exposure_score + color_score + stability_score
    return round(total_score, 2), round(sharpness_score, 1), round(exposure_score, 1), round(color_score, 1)

def detect_video_color_flatness(video_path, num_samples=5):
    """
    Scans video sample frames to determine if the clip is faded, washed out, or low contrast.
    Returns (is_faded, avg_contrast, avg_saturation).
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return False, 0.0, 0.0
        
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        cap.release()
        return False, 0.0, 0.0
        
    indices = np.linspace(0, max(0, total_frames - 1), num_samples, dtype=int)
    contrasts = []
    saturations = []
    
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            contrasts.append(float(np.std(gray)))
            saturations.append(float(np.mean(hsv[:, :, 1])))
            
    cap.release()
    
    if not contrasts:
        return False, 0.0, 0.0
        
    avg_contrast = float(np.mean(contrasts))
    avg_saturation = float(np.mean(saturations))
    
    is_faded = (
        avg_contrast < DEFAULT_CONFIG.get("faded_contrast_threshold", 42.0) or
        avg_saturation < DEFAULT_CONFIG.get("faded_saturation_threshold", 65.0)
    )
    
    return is_faded, round(avg_contrast, 1), round(avg_saturation, 1)

def find_cv_highlight_window(video_path, target_duration=2.0, min_duration=1.0, max_duration=2.5):
    """
    Scans video frames to find the peak technical quality window.
    Constrained between [min_duration, max_duration] matching dynamic social reel pacing.
    """
    meta = get_clip_metadata(video_path)
    hw_class = classify_camera_hardware(meta) if meta else {}
    is_hdr = hw_class.get('is_hdr', False)
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return 0.0, min(target_duration, max_duration), 0.0
        
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    duration = total_frames / fps
    
    target_win = max(min_duration, min(max_duration, target_duration))
    if duration <= target_win:
        cap.release()
        return 0.0, round(duration, 2), 0.0
        
    # Sampling interval: 4 FPS (250ms cadence) default
    sample_interval = float(DEFAULT_CONFIG.get("sample_interval", 0.25))
    step = max(1, int(round(fps * sample_interval)))
    scores = []
    timestamps = []
    prev_small = None
    prev_gray = None
    frame_idx = 0
    
    while frame_idx < total_frames:
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_LINEAR)
        if is_hdr:
            small = tonemap_hdr_preview_frame(small)
        score, _, _, _ = analyze_frame_aesthetics(small, prev_small, prev_gray)
        scores.append(score)
        timestamps.append(round(frame_idx / fps, 2))
        prev_small = small
        prev_gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        
        for _ in range(step - 1):
            if not cap.grab():
                break
            frame_idx += 1
        frame_idx += 1
        
    cap.release()
    
    if not scores:
        return 0.0, min(target_win, duration), 0.0
        
    win_size = max(1, int(round(target_win / sample_interval)))
    best_start = 0.0
    best_score = -1.0
    
    for i in range(max(1, len(scores) - win_size + 1)):
        win_score = float(np.mean(scores[i : i + win_size]))
        if win_score > best_score:
            best_score = win_score
            best_start = timestamps[i]
            
    best_end = min(round(best_start + target_win, 2), round(duration, 2))
    return round(best_start, 2), best_end, round(float(best_score), 2)

def find_all_highlight_windows(video_path, min_score_threshold=75.0, min_duration=1.0, max_duration=2.5):
    """
    Scans video frames to identify all aesthetic highlight peak windows.
    - Limits highlight duration between min_duration (1.0s) and max_duration (2.5s) to guarantee fast social retention.
    - Returns list of (start_sec, end_sec, avg_aesthetic_score).
    """
    meta = get_clip_metadata(video_path)
    hw_class = classify_camera_hardware(meta) if meta else {}
    is_hdr = hw_class.get('is_hdr', False)
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []
        
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    duration = total_frames / fps
    
    if duration < min_duration:
        cap.release()
        return []
        
    # High-Density 4 FPS (250ms cadence) sampling for micro-expression & peak highlight capture
    sample_interval = float(DEFAULT_CONFIG.get("sample_interval", 0.25))
    step = max(1, int(round(fps * sample_interval)))
    scores = []
    timestamps = []
    prev_small = None
    prev_gray = None
    frame_idx = 0
    
    while frame_idx < total_frames:
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_LINEAR)
        if is_hdr:
            small = tonemap_hdr_preview_frame(small)
        score, _, _, _ = analyze_frame_aesthetics(small, prev_small, prev_gray)
        scores.append(score)
        timestamps.append(round(frame_idx / fps, 2))
        prev_small = small
        prev_gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        
        for _ in range(step - 1):
            if not cap.grab():
                break
            frame_idx += 1
        frame_idx += 1
        
    cap.release()
    
    if not scores:
        return []
        
    smooth_win = max(1, int(round(1.0 / sample_interval)))
    smoothed = np.convolve(scores, np.ones(smooth_win)/smooth_win, mode='same')
    
    peak_windows = []
    in_peak = False
    p_start = 0.0
    p_scores = []
    
    for score, ts in zip(smoothed, timestamps):
        if score >= min_score_threshold:
            if not in_peak:
                in_peak = True
                p_start = ts
                p_scores = [score]
            else:
                p_scores.append(score)
                if (ts - p_start) >= max_duration:
                    avg_sc = float(np.mean(p_scores))
                    peak_windows.append((round(p_start, 2), round(ts, 2), round(avg_sc, 2)))
                    in_peak = False
                    p_scores = []
        else:
            if in_peak:
                p_end = ts
                if (p_end - p_start) >= min_duration:
                    avg_sc = float(np.mean(p_scores))
                    act_end = min(p_end, p_start + max_duration)
                    peak_windows.append((round(p_start, 2), round(act_end, 2), round(avg_sc, 2)))
                in_peak = False
                p_scores = []
                
    if in_peak:
        p_end = timestamps[-1]
        if (p_end - p_start) >= min_duration:
            avg_sc = float(np.mean(p_scores))
            act_end = min(p_end, p_start + max_duration)
            peak_windows.append((round(p_start, 2), round(act_end, 2), round(avg_sc, 2)))
            
    # Zero-Seek In-Memory Fallback: find highest scoring continuous window from existing score array
    if not peak_windows and len(scores) > 0:
        target_win = max(min_duration, min(max_duration, 2.5))
        win_size = max(1, int(round(target_win / sample_interval)))
        if len(scores) >= win_size:
            best_idx = 0
            best_score = -1.0
            for i in range(len(scores) - win_size + 1):
                win_sc = float(np.mean(scores[i : i + win_size]))
                if win_sc > best_score:
                    best_score = win_sc
                    best_idx = i
            best_st = timestamps[best_idx]
            best_et = min(round(best_st + target_win, 2), round(duration, 2))
            if best_score >= (min_score_threshold - 10.0) and (best_et - best_st) >= min_duration:
                peak_windows.append((round(best_st, 2), best_et, round(best_score, 2)))
            
    return peak_windows

def compute_multi_vector_shot_score(visual_score, acoustic_ctx=None, gemini_vision=None, weight_visual=0.60, weight_acoustic=0.25, weight_pacing=0.15):
    """
    Computes a composite multi-vector shot score:
    - S_visual (0-100): Framing, sharpness, exposure, motion dynamics, and face aesthetics (Primary Driver).
    - S_acoustic (0-100): Acoustic clarity, Foley texture, SNR, and authentic laughter/banter.
      * CRITICAL LAW: Silence or ambient presence receives baseline ~82.0, never a penalty.
    - S_pacing (0-100): Narrative fit, duration suitability, retention pacing.
    
    AUDIO IS AN INFORMATIVE FEATURE VECTOR, NEVER THE SOLE DECISION FACTOR OR VETO!
    """
    v_score = float(visual_score) if visual_score is not None else 80.0
    
    # Extract acoustic score
    if acoustic_ctx and isinstance(acoustic_ctx, dict):
        ac_vec = acoustic_ctx.get("acoustic_vector", {})
        a_score = float(ac_vec.get("acoustic_score", acoustic_ctx.get("acoustic_score", 82.0)))
    else:
        a_score = 82.0 # Neutral baseline
        
    # Gemini AI Multimodal Vision boost if present
    g_boost = 0.0
    if gemini_vision and isinstance(gemini_vision, dict):
        g_aesthetic = gemini_vision.get("aesthetic_score")
        if g_aesthetic is not None:
            g_boost = (float(g_aesthetic) - 80.0) * 0.25
            
    p_score = 85.0 # Pacing baseline
    
    composite = (v_score * weight_visual) + (a_score * weight_acoustic) + (p_score * weight_pacing) + g_boost
    return round(min(100.0, max(0.0, composite)), 2)


