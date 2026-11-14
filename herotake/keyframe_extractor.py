import os
import json
import math
import subprocess
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from .config import FFMPEG_PATH, get_output_dir, DEFAULT_CONFIG
    from .analyzer import get_clip_metadata, classify_camera_hardware, tonemap_hdr_preview_frame
    from .audio_scanner import scan_clip_audio_context
except ImportError:
    from herotake.config import FFMPEG_PATH, get_output_dir, DEFAULT_CONFIG
    from herotake.analyzer import get_clip_metadata, classify_camera_hardware, tonemap_hdr_preview_frame
    from herotake.audio_scanner import scan_clip_audio_context


def format_timestamp_hud(timestamp_sec):
    """
    Formats seconds into a compact HUD timestamp string (e.g. '04.2s' or '01:15.4s').
    """
    if timestamp_sec < 60.0:
        return f"{timestamp_sec:04.1f}s"
    else:
        m = int(timestamp_sec // 60)
        s = timestamp_sec % 60
        return f"{m:02d}:{s:04.1f}s"

def determine_storybook_canvas_layout(aspect="9:16", is_portrait_video=False, density="ultra"):
    """
    Returns (canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h)
    dynamically optimized for video orientation with 0px black padding / zero letterbox voids.

    density options:
    - "ultra" (Default): 96 snapshots per sheet (8x12 portrait, 6x16 landscape) -> 24.0s @ 4 FPS (250ms cadence)
    - "high": 48 snapshots per sheet (6x8 portrait, 4x12 landscape) -> 12.0s @ 4 FPS
    - "medium": 36 snapshots per sheet (6x6 portrait, 4x9 landscape) -> 9.0s @ 4 FPS
    - "standard": 12 snapshots per sheet (3x4 portrait, 2x6 landscape) -> legacy
    """
    header_h = 64 if density == "ultra" else (56 if density in ("high", "medium") else 44)

    if density == "ultra":
        canvas_w = 1920 if aspect == "9:16" else 2560
        if aspect == "9:16":
            if is_portrait_video:
                # 9:16 portrait video on 9:16 vertical page: 8 columns x 12 rows = 96 cells
                cols = 8
                rows = 12
                cell_w = canvas_w // cols              # 240 px
                cell_h = int(round(cell_w * 16 / 9))   # 427 px
            else:
                # 16:9 landscape footage on 9:16 vertical page: 6 columns x 16 rows = 96 cells
                cols = 6
                rows = 16
                cell_w = canvas_w // cols              # 320 px
                cell_h = int(round(cell_w * 9 / 16))   # 180 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h
        else:
            # 16:9 widescreen canvas
            if is_portrait_video:
                cols = 16
                rows = 6
                cell_w = canvas_w // cols              # 160 px
                cell_h = int(round(cell_w * 16 / 9))   # 284 px
            else:
                cols = 12
                rows = 8
                cell_w = canvas_w // cols              # 213 px
                cell_h = int(round(cell_w * 9 / 16))   # 120 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h

    elif density == "high":
        canvas_w = 1440 if aspect == "9:16" else 1920
        if aspect == "9:16":
            if is_portrait_video:
                # 9:16 portrait video on 9:16 vertical page: 6 columns x 8 rows = 48 cells
                cols = 6
                rows = 8
                cell_w = canvas_w // cols              # 240 px
                cell_h = int(round(cell_w * 16 / 9))   # 427 px
            else:
                # 16:9 landscape footage on 9:16 vertical page: 4 columns x 12 rows = 48 cells
                cols = 4
                rows = 12
                cell_w = canvas_w // cols              # 360 px
                cell_h = int(round(cell_w * 9 / 16))   # 203 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h
        else:
            # 16:9 widescreen canvas
            if is_portrait_video:
                cols = 12
                rows = 4
                cell_w = canvas_w // cols              # 160 px
                cell_h = int(round(cell_w * 16 / 9))   # 284 px
            else:
                cols = 8
                rows = 6
                cell_w = canvas_w // cols              # 240 px
                cell_h = int(round(cell_w * 9 / 16))   # 135 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h

    elif density == "medium":
        canvas_w = 1440 if aspect == "9:16" else 1920
        if aspect == "9:16":
            if is_portrait_video:
                cols = 6
                rows = 6
                cell_w = canvas_w // cols              # 240 px
                cell_h = int(round(cell_w * 16 / 9))   # 427 px
            else:
                cols = 4
                rows = 9
                cell_w = canvas_w // cols              # 360 px
                cell_h = int(round(cell_w * 9 / 16))   # 203 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h
        else:
            if is_portrait_video:
                cols = 9
                rows = 4
                cell_w = canvas_w // cols
                cell_h = int(round(cell_w * 16 / 9))
            else:
                cols = 6
                rows = 6
                cell_w = canvas_w // cols
                cell_h = int(round(cell_w * 9 / 16))
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h

    else:
        # Standard legacy 12-cell layout
        canvas_w = 720 if aspect == "9:16" else 1280
        if aspect == "9:16":
            if is_portrait_video:
                cols = 3
                rows = 4
                cell_w = canvas_w // cols              # 240 px
                cell_h = int(round(cell_w * 16 / 9))   # 427 px
            else:
                cols = 2
                rows = 6
                cell_w = canvas_w // cols              # 360 px
                cell_h = int(round(cell_w * 9 / 16))   # 203 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h
        else:
            if is_portrait_video:
                cols = 6
                rows = 2
                cell_w = canvas_w // cols              # 213 px
                cell_h = int(round(cell_w * 16 / 9))   # 379 px
            else:
                cols = 4
                rows = 3
                cell_w = canvas_w // cols              # 320 px
                cell_h = int(round(cell_w * 9 / 16))   # 180 px
            target_cells = cols * rows
            canvas_h = header_h + (rows * cell_h)
            return canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h

def fit_frame_to_cell(frame_bgr, target_w, target_h):
    """
    Scales frame to fit within target cell dimensions strictly preserving native aspect ratio.
    Centers the scaled image on a clean dark slate background with zero distortion.
    Returns: (cell_image, (off_x, off_y, new_w, new_h))
    """
    cell = np.zeros((target_h, target_w, 3), dtype=np.uint8)
    cell[:, :] = (16, 16, 20) # Dark Slate Canvas
    
    if frame_bgr is None:
        return cell, (0, 0, target_w, target_h)
        
    src_h, src_w = frame_bgr.shape[:2]
    if src_w <= 0 or src_h <= 0:
        return cell, (0, 0, target_w, target_h)
        
    scale = min(target_w / src_w, target_h / src_h)
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    
    interp = cv2.INTER_LINEAR if (src_w > 800 or src_h > 800) else cv2.INTER_AREA
    resized = cv2.resize(frame_bgr, (new_w, new_h), interpolation=interp)
    
    off_x = (target_w - new_w) // 2
    off_y = (target_h - new_h) // 2
    cell[off_y : off_y + new_h, off_x : off_x + new_w] = resized
    return cell, (off_x, off_y, new_w, new_h)

def render_cell_hud(cell_bgr, img_bounds, timestamp_sec, score=None, is_peak=False, min_aesthetic_score=75.0):
    """
    Draws semi-transparent HUD badges (timestamp) and subtle border
    strictly pinned to the actual image rectangle bounds (off_x, off_y, new_w, new_h),
    preventing any floating text or borders in empty padding.
    """
    cell = cell_bgr.copy()
    off_x, off_y, new_w, new_h = img_bounds
    
    # 1. Top-Left Timestamp Badge (pinned inside the top-left of the actual image)
    ts_text = format_timestamp_hud(timestamp_sec)
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.38
    thickness = 1
    (ts_w, ts_h), _ = cv2.getTextSize(ts_text, font, font_scale, thickness)
    
    bx = off_x + 4
    by = off_y + 4
    cv2.rectangle(cell, (bx, by), (bx + ts_w + 8, by + ts_h + 8), (18, 18, 20), -1)
    cv2.rectangle(cell, (bx, by), (bx + ts_w + 8, by + ts_h + 8), (55, 55, 60), 1)
    cv2.putText(cell, ts_text, (bx + 4, by + ts_h + 4), font, font_scale, (245, 245, 245), thickness, cv2.LINE_AA)
    
    # 2. Subtle Clean Image Border (pinned to exact image boundary)
    cv2.rectangle(cell, (off_x, off_y), (off_x + new_w - 1, off_y + new_h - 1), (45, 45, 50), 1)
        
    return cell

def compute_adaptive_timestamps(start_sec, end_sec, target_cells, candidate_peaks):
    """
    Generates content-aware, peak-anchored timestamps across [start_sec, end_sec].
    Allocates 50% of slots to uniform timeline coverage and 50% to aesthetic peak zooms.
    """
    dur = max(0.1, end_sec - start_sec)
    
    # Candidate peaks within this time chunk
    chunk_peaks = [
        (max(start_sec, p['start_sec']), min(end_sec, p['end_sec']), p.get('aesthetic_score', 75.0))
        for p in candidate_peaks
        if p['end_sec'] > start_sec and p['start_sec'] < end_sec
    ]
    
    num_uniform = target_cells // 2
    num_peak = target_cells - num_uniform
    
    # 1. Base uniform timeline distribution
    uniform_ts = np.linspace(start_sec + 0.1, max(start_sec + 0.1, end_sec - 0.1), num_uniform).tolist()
    
    # 2. Peak-focused timestamps
    peak_ts = []
    if chunk_peaks:
        slots_per_peak = max(1, num_peak // len(chunk_peaks))
        for p_st, p_end, _ in chunk_peaks:
            p_dur = max(0.1, p_end - p_st)
            pts = np.linspace(p_st + 0.1, max(p_st + 0.1, p_end - 0.1), slots_per_peak).tolist()
            peak_ts.extend(pts)
            
    # Combine & deduplicate within 0.25s tolerance
    combined = sorted(list(set(uniform_ts + peak_ts)))
    filtered = []
    for t in combined:
        if not filtered or (t - filtered[-1]) >= 0.25:
            filtered.append(round(t, 2))
            
    # Pad or trim to exactly target_cells
    if len(filtered) < target_cells:
        filler = np.linspace(start_sec + 0.2, max(start_sec + 0.2, end_sec - 0.2), target_cells).tolist()
        for ft in filler:
            if not any(abs(ft - x) < 0.2 for x in filtered):
                filtered.append(round(ft, 2))
                if len(filtered) >= target_cells:
                    break
        filtered = sorted(filtered[:target_cells])
        while len(filtered) < target_cells:
            filtered.append(round(start_sec + (len(filtered) * (dur / target_cells)), 2))
            filtered = sorted(filtered)
            
    elif len(filtered) > target_cells:
        indices = np.linspace(0, len(filtered) - 1, target_cells, dtype=int)
        filtered = [filtered[i] for i in indices]
        
    return [round(t, 2) for t in sorted(filtered[:target_cells])]

def extract_frame_at_timestamp(cap, timestamp_sec, fps):
    """
    Extracts and returns a BGR frame at the given timestamp using OpenCV.
    """
    cap.set(cv2.CAP_PROP_POS_MSEC, timestamp_sec * 1000.0)
    ret, frame = cap.read()
    if not ret or frame is None:
        frame_idx = max(0, int(timestamp_sec * fps))
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        
    return frame if (ret and frame is not None) else None

def generate_project_overview_sheet(clip_entries, keyframes_dir, aspect="9:16"):
    """
    Creates a master contact sheet tiling the #1 highest-scoring hero frame from each clip in the target aspect ratio.
    """
    total_clips = len(clip_entries)
    if total_clips == 0:
        return None
        
    # Check orientation of clips
    has_portrait = any(
        (int(c.get("resolution", "1920x1080").split("x")[0]) < int(c.get("resolution", "1920x1080").split("x")[1]))
        for c in clip_entries if "x" in c.get("resolution", "")
    )
    
    if aspect == "9:16":
        canvas_w = 720
        header_h = 44
        if has_portrait:
            cols = 3
            rows = max(1, math.ceil(total_clips / 3))
            cell_w = canvas_w // cols              # 240 px
            cell_h = int(round(cell_w * 16 / 9))   # 427 px (exact 9:16 portrait cell)
        else:
            cols = 2
            rows = max(1, math.ceil(total_clips / 2))
            cell_w = canvas_w // cols              # 360 px
            cell_h = int(round(cell_w * 9 / 16))   # 203 px (exact 16:9 landscape cell)
        canvas_h = max(1280, header_h + (rows * cell_h))
    else:
        canvas_w = 1280
        header_h = 44
        if has_portrait:
            cols = min(6, max(3, total_clips))
            rows = max(1, math.ceil(total_clips / cols))
            cell_w = canvas_w // cols              # 213 px
            cell_h = int(round(cell_w * 16 / 9))   # 379 px
        else:
            cols = min(4, max(2, total_clips))
            rows = max(1, math.ceil(total_clips / cols))
            cell_w = canvas_w // cols              # 320 px
            cell_h = int(round(cell_w * 9 / 16))   # 180 px (exact 16:9 landscape cell)
        canvas_h = max(720, header_h + (rows * cell_h))
    
    canvas = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)
    canvas[:header_h, :] = (18, 22, 28)
    
    total_candidates = sum(len(c.get("candidate_peaks", [])) for c in clip_entries)
    hdr_title = f"PROJECT MASTER REEL OVERVIEW | Total Clips: {total_clips} | Candidate Windows: {total_candidates}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(canvas, hdr_title, (12, 28), font, 0.44, (245, 245, 250), 1, cv2.LINE_AA)
    cv2.line(canvas, (0, header_h - 1), (canvas_w, header_h - 1), (50, 55, 65), 1)
    
    for idx, entry in enumerate(clip_entries):
        if idx >= (cols * rows):
            break
            
        c_path = entry["filename"]
        peaks = entry.get("candidate_peaks", [])
        meta_dur = entry.get("duration_sec", 0.0)
        
        # Pick peak timestamp or middle of clip
        has_peak = len(peaks) > 0
            
        # Fast path: use cached hero frame/cell if available from single-pass scan
        is_hdr_clip = entry.get("hardware_profile", {}).get("is_hdr", False)
        if "hero_frame" in entry and entry["hero_frame"] is not None:
            hero_bgr = entry["hero_frame"]
            cell, (off_x, off_y, new_w, new_h) = fit_frame_to_cell(hero_bgr, cell_w, cell_h)
        else:
            best_p = peaks[0] if peaks else None
            sample_ts = (best_p["start_sec"] + best_p["end_sec"]) / 2.0 if best_p else meta_dur * 0.5
            cap = cv2.VideoCapture(c_path)
            frame = extract_frame_at_timestamp(cap, sample_ts, entry.get("fps", 60.0))
            cap.release()
            if is_hdr_clip and frame is not None:
                frame = tonemap_hdr_preview_frame(frame)
            cell, (off_x, off_y, new_w, new_h) = fit_frame_to_cell(frame, cell_w, cell_h)
            
        # Draw Overview HUD Badges pinned to image bounds
        hdr_tag = " [HDR]" if is_hdr_clip else ""
        base_label = f"#{entry['sequence_id']:02d} {entry['basename'][:9]}{hdr_tag}"
        bx = off_x + 4
        by = off_y + 4
        label_w = min(120, max(50, new_w - 70))
        cv2.rectangle(cell, (bx, by), (bx + label_w, by + 18), (15, 15, 18), -1)
        cv2.rectangle(cell, (bx, by), (bx + label_w, by + 18), (55, 55, 60), 1)
        cv2.putText(cell, base_label, (bx + 3, by + 13), font, 0.32, (245, 245, 245), 1, cv2.LINE_AA)

        dur_label = f"{meta_dur:.1f}s"
        cv2.rectangle(cell, (bx, off_y + new_h - 20), (bx + 55, off_y + new_h - 4), (15, 15, 18), -1)
        cv2.putText(cell, dur_label, (bx + 3, off_y + new_h - 8), font, 0.30, (200, 200, 205), 1, cv2.LINE_AA)
        
        # Subtle clean border
        cv2.rectangle(cell, (off_x, off_y), (off_x + new_w - 1, off_y + new_h - 1), (45, 45, 50), 1)
            
        r = idx // cols
        c = idx % cols
        y1 = header_h + (r * cell_h)
        y2 = y1 + cell_h
        x1 = c * cell_w
        x2 = x1 + cell_w
        canvas[y1:y2, x1:x2] = cell
        
    overview_path = os.path.join(keyframes_dir, "project_overview_sheet.jpg")
    cv2.imwrite(overview_path, canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
    return overview_path

def extract_clip_cell_stream_hw(clip_path, cell_w, cell_h, sample_interval, meta, is_hdr):
    """
    Hardware-accelerated video decoding pipe via FFmpeg (-hwaccel d3d11va):
    - Uses Intel GPU fixed-function hardware decoder for fast 4K decoding.
    - Scales and pads frames directly inside FFmpeg filter graph.
    - Streams raw pre-sized BGR24 cell buffers directly into NumPy arrays.
    - Applies instant HDR tone-mapping only to active cell patch.
    Returns: sampled_records = [(ts, cell_frame_bgr, img_bounds), ...] or None
    """
    src_w = meta.get('width', 1920)
    src_h = meta.get('height', 1080)
    if src_w <= 0 or src_h <= 0:
        return None
        
    scale = min(cell_w / src_w, cell_h / src_h)
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    off_x = (cell_w - new_w) // 2
    off_y = (cell_h - new_h) // 2
    img_bounds = (off_x, off_y, new_w, new_h)
    
    target_fps = 1.0 / float(sample_interval) if sample_interval > 0 else 1.0
    vf_filter = f"fps={target_fps:.2f},scale={new_w}:{new_h},pad={cell_w}:{cell_h}:{off_x}:{off_y}:color=0x101014"
    
    bytes_per_frame = cell_w * cell_h * 3
    cmd = [
        FFMPEG_PATH,
        "-hwaccel", "d3d11va",
        "-i", clip_path,
        "-vf", vf_filter,
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-"
    ]
    
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        records = []
        frame_idx = 0
        
        while True:
            raw_buf = proc.stdout.read(bytes_per_frame)
            if not raw_buf or len(raw_buf) < bytes_per_frame:
                break
                
            cell_frame = np.frombuffer(raw_buf, dtype=np.uint8).reshape((cell_h, cell_w, 3)).copy()
            if is_hdr:
                patch = cell_frame[off_y : off_y + new_h, off_x : off_x + new_w]
                cell_frame[off_y : off_y + new_h, off_x : off_x + new_w] = tonemap_hdr_preview_frame(patch)
                
            ts = round(frame_idx * sample_interval, 2)
            records.append((ts, cell_frame, img_bounds))
            frame_idx += 1
            
        proc.stdout.close()
        proc.wait()
        
        if len(records) > 0:
            return records
    except Exception:
        pass
        
    return None

def process_single_clip_storyboard(clip_path, idx, keyframes_dir, min_aesthetic_score=75.0, aspect="9:16", chunk_duration=None, fps_sample=2.0, adaptive_fps=False, density="high"):
    """
    High-Performance In-Memory Storyboard Extraction Pipeline:
    1. Hardware-accelerated GPU stream decode via FFmpeg (-hwaccel d3d11va) at 0.5s cadence (2 FPS).
    2. Assembles high-density contact sheets (>12 snapshots, up to 48 cells per board).
    3. Dynamically synchronizes chunk duration with target cells to guarantee zero skipped frames.
    """
    meta = get_clip_metadata(clip_path)
    if not meta:
        return None

    dur = meta['duration']
    fps = meta.get('fps', 60.0)
    hw_class = classify_camera_hardware(meta)
    base_name = os.path.splitext(os.path.basename(clip_path))[0]
    
    is_portrait = meta['width'] < meta['height']
    is_hdr = hw_class.get('is_hdr', False)
    canvas_w, canvas_h, header_h, cols, rows, target_cells, cell_w, cell_h = determine_storybook_canvas_layout(aspect, is_portrait_video=is_portrait, density=density)
    
    # Storyboard Sampling Rate: Default 4 FPS (250ms cadence) for micro-expression capture
    if fps_sample is not None and float(fps_sample) > 0:
        sample_interval = 1.0 / float(fps_sample)
    else:
        sample_interval = 0.25 # 4 FPS standard (250ms cadence)
        
    step_frames = max(1, int(round(fps * sample_interval)))
    
    # 1. Primary fast path: Hardware-accelerated GPU stream decode via FFmpeg (-hwaccel d3d11va)
    sampled_records = extract_clip_cell_stream_hw(clip_path, cell_w, cell_h, sample_interval, meta, is_hdr)
    
    # 2. Fallback path: In-process OpenCV decode if hardware stream fails or is unavailable
    if not sampled_records:
        cap = cv2.VideoCapture(clip_path)
        if not cap.isOpened():
            return None
            
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        sampled_records = []
        frame_idx = 0
        
        while frame_idx < total_frames:
            ret, frame = cap.read()
            if not ret or frame is None:
                break
                
            ts = round(frame_idx / fps, 2)
            cell_frame, img_bounds = fit_frame_to_cell(frame, cell_w, cell_h)
            if is_hdr:
                off_x, off_y, new_w, new_h = img_bounds
                patch = cell_frame[off_y : off_y + new_h, off_x : off_x + new_w]
                cell_frame[off_y : off_y + new_h, off_x : off_x + new_w] = tonemap_hdr_preview_frame(patch)
            
            sampled_records.append((ts, cell_frame, img_bounds))
            for _ in range(step_frames - 1):
                if not cap.grab():
                    break
                frame_idx += 1
            frame_idx += 1
            
        cap.release()
        
    if not sampled_records:
        return None
        
    # Construct candidate rhythm windows (1.0s - 4.5s)
    candidate_peaks = []
    min_dur = DEFAULT_CONFIG.get("min_segment_duration", 1.0)
    max_dur = DEFAULT_CONFIG.get("max_segment_duration", 4.5)
    target_window = 3.5  # Ideal social cut length
    
    if dur <= max_dur:
        candidate_peaks.append({
            "peak_index": 1,
            "start_sec": 0.0,
            "end_sec": round(dur, 2),
            "duration_sec": round(dur, 2),
            "fast_pass_cadence": True,
            "aesthetic_score": None
        })
    else:
        num_windows = max(1, int(round(dur / target_window)))
        win_dur = dur / num_windows
        for w_idx in range(num_windows):
            w_st = round(w_idx * win_dur, 2)
            w_et = round(min(dur, (w_idx + 1) * win_dur), 2)
            if (w_et - w_st) >= min_dur:
                candidate_peaks.append({
                    "peak_index": len(candidate_peaks) + 1,
                    "start_sec": w_st,
                    "end_sec": w_et,
                    "duration_sec": round(w_et - w_st, 2),
                    "fast_pass_cadence": True,
                    "aesthetic_score": None
                })

    # Hero frame for master project overview sheet
    mid_ts = dur * 0.5
    match_r = min(sampled_records, key=lambda r: abs(r[0] - mid_ts))
    h_ts, h_cell, (h_ox, h_oy, h_nw, h_nh) = match_r
    hero_frame = h_cell[h_oy : h_oy + h_nh, h_ox : h_ox + h_nw].copy()

    # 2. Granular Multi-Page Storybook Chunking
    # Automatically size chunk so every cell on the board is exactly sample_interval (0.5s) apart
    if chunk_duration is not None and float(chunk_duration) > 0 and float(chunk_duration) != 15.0:
        chunk_size = float(chunk_duration)
    else:
        chunk_size = target_cells * sample_interval  # 48 * 0.5s = 24.0s per sheet!

    if dur <= chunk_size:
        chunks = [(0.0, dur)]
    else:
        num_chunks = math.ceil(dur / chunk_size)
        chunks = []
        for ch_i in range(num_chunks):
            st = ch_i * chunk_size
            et = min(dur, (ch_i + 1) * chunk_size)
            chunks.append((st, et))

    storyboard_images = []
    all_cells = []

    for ch_idx, (ch_st, ch_et) in enumerate(chunks, 1):
        chunk_records = [r for r in sampled_records if ch_st <= r[0] < ch_et + 0.001]
        if not chunk_records:
            chunk_records = sampled_records[:target_cells]
            
        selected = chunk_records[:target_cells]
            
        cells_bgr = []
        for c_idx, (ts, base_cell, img_bounds) in enumerate(selected, 1):
            hud_cell = render_cell_hud(base_cell, img_bounds, ts)
            cells_bgr.append(hud_cell)
            
            peak_match = next((p['peak_index'] for p in candidate_peaks if p['start_sec'] <= ts <= p['end_sec']), 1)
            all_cells.append({
                "cell_index": len(all_cells) + 1,
                "timestamp_sec": ts,
                "fast_pass_sample": True,
                "is_peak": False,
                "aesthetic_score": None,
                "peak_index": peak_match
            })

        # Assemble Storyboard Canvas
        canvas = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)
        canvas[:header_h, :] = (20, 20, 24) # Dark Slate Header
        
        dur_label = f"{meta['duration']:.1f}s"
        chunk_label = f" [Part {ch_idx}/{len(chunks)}: {ch_st:.0f}s-{ch_et:.0f}s]" if len(chunks) > 1 else ""
        hdr_left = f"CLIP #{idx:02d}: {base_name}{chunk_label}"
        hdr_tag = " | HDR 10-bit" if is_hdr else ""
        hdr_sub = f"Dur: {dur_label} | {meta['width']}x{meta['height']} @ {fps:.1f}fps | Aspect: {aspect}{hdr_tag} | Grid: {cols}x{rows} ({target_cells} cells)"
        hdr_right = f"Windows: {len(candidate_peaks)} | {len(all_cells)} Frames @ {1.0/sample_interval:.0f} FPS ({sample_interval*1000:.0f}ms)"
        
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale_title = 0.56 if canvas_w >= 1800 else (0.50 if canvas_w >= 1200 else 0.42)
        font_scale_sub = 0.42 if canvas_w >= 1800 else (0.38 if canvas_w >= 1200 else 0.35)
        pad_x = 16 if canvas_w >= 1800 else 12
        y_title = 26 if header_h >= 60 else 22
        y_sub = 50 if header_h >= 60 else 44
        y_right = 36 if header_h >= 60 else 32
        cv2.putText(canvas, hdr_left, (pad_x, y_title), font, font_scale_title, (245, 245, 250), 1, cv2.LINE_AA)
        cv2.putText(canvas, hdr_sub, (pad_x, y_sub), font, font_scale_sub, (180, 180, 190), 1, cv2.LINE_AA)
        (r_w, _), _ = cv2.getTextSize(hdr_right, font, font_scale_title, 1)
        cv2.putText(canvas, hdr_right, (canvas_w - r_w - pad_x, y_right), font, font_scale_title, (0, 220, 120), 1, cv2.LINE_AA)

        cv2.line(canvas, (0, header_h - 1), (canvas_w, header_h - 1), (50, 50, 55), 1)

        # Place cells into grid
        for c_i, cell in enumerate(cells_bgr):
            r = c_i // cols
            c = c_i % cols
            y1 = header_h + (r * cell_h)
            y2 = y1 + cell_h
            x1 = c * cell_w
            x2 = x1 + cell_w
            canvas[y1:y2, x1:x2] = cell

        sheet_name = f"clip_{idx:02d}_storyboard_part{ch_idx:02d}_{base_name}.jpg" if len(chunks) > 1 else f"clip_{idx:02d}_storyboard_{base_name}.jpg"
        out_path = os.path.join(keyframes_dir, sheet_name)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        cv2.imwrite(out_path, canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
        storyboard_images.append(os.path.abspath(out_path))

    stream_meta = {
        "device_make": meta.get("device_make"),
        "device_model": meta.get("device_model"),
        "lens_info": meta.get("lens_info"),
        "codec": meta.get("codec_name"),
        "bit_depth": meta.get("bit_depth", "8-bit"),
        "is_hdr": meta.get("is_hdr", False),
        "color_space": meta.get("color_space", "bt709"),
        "color_transfer": meta.get("color_transfer", "bt709"),
        "color_primaries": meta.get("color_primaries", "bt709"),
        "capture_fps": meta.get("capture_fps"),
        "creation_time": meta.get("creation_time"),
        "location": meta.get("location")
    }

    # Audio Context & Take Quality Audit (<25ms, never eliminates B-roll)
    try:
        audio_ctx = scan_clip_audio_context(clip_path, meta)
    except Exception as e:
        audio_ctx = {
            "has_audio": False,
            "has_speech": False,
            "audio_type": "unknown",
            "take_status": "pure_visual_broll",
            "confidence": 1.0,
            "usable_in_sec": 0.0,
            "usable_out_sec": round(dur, 2),
            "transcript": "",
            "editorial_notes": f"Audio scan fallback: {e}. Preserved as visual asset."
        }

    clip_entry = {
        "sequence_id": idx,
        "filename": os.path.abspath(clip_path),
        "basename": os.path.basename(clip_path),
        "file_size_mb": round(os.path.getsize(clip_path) / (1024 * 1024), 2) if os.path.exists(clip_path) else 0.0,
        "duration_sec": round(dur, 2),
        "resolution": f"{meta['width']}x{meta['height']}",
        "fps": meta['fps'],
        "pix_fmt": meta['pix_fmt'],
        "color_transfer": meta['color_transfer'],
        "hardware_profile": hw_class,
        "stream_metadata": stream_meta,
        "audio_context": audio_ctx,
        "storyboard_images": storyboard_images,
        "target_aspect": aspect,
        "total_storyboard_pages": len(storyboard_images),
        "total_sampled_frames": len(all_cells),
        "cells": all_cells,
        "candidate_peaks": candidate_peaks,
        "hero_frame": hero_frame
    }
    return clip_entry

def extract_clip_keyframes(video_files, input_dir=None, output_dir=None, aspect="9:16", chunk_duration=None, min_aesthetic_score=75.0, workers=4, fps_sample=4.0, adaptive_fps=False, density="ultra"):
    """
    Parallel Fast Storybook Contact Sheet Generator.
    Generates ultra-density chapter storyboards (96 snapshots @ 4 FPS / 0.25s cadence = 24.0s per page)
    with burned HUD timecode badges.
    Input clips are processed strictly in descending order of file size (largest to smallest)
    to maximize thread pool efficiency and eliminate tail latency.
    """
    if not video_files:
        return None
        
    if output_dir:
        ai_edits_dir = os.path.abspath(output_dir)
        os.makedirs(ai_edits_dir, exist_ok=True)
        os.makedirs(os.path.join(ai_edits_dir, "Deliveries"), exist_ok=True)
        if input_dir is None and video_files:
            input_dir = os.path.dirname(os.path.abspath(video_files[0]))
    elif input_dir is None:
        input_dir = os.path.dirname(os.path.abspath(video_files[0]))
        ai_edits_dir = get_output_dir(input_dir)
    elif os.path.basename(os.path.normpath(input_dir)).lower() in ("ai_edits", "ai_projects"):
        ai_edits_dir = os.path.abspath(input_dir)
        input_dir = os.path.dirname(ai_edits_dir)
    else:
        ai_edits_dir = get_output_dir(input_dir)
        
    keyframes_dir = os.path.join(ai_edits_dir, "temp_keyframes")
    os.makedirs(keyframes_dir, exist_ok=True)
    
    # Isolate OpenCV threads per worker to prevent intra-op thread contention on 4-core CPUs
    cv2.setNumThreads(1)
    
    # Sort video files strictly descending by file size (largest to smallest)
    video_files = sorted(
        video_files,
        key=lambda f: os.path.getsize(f) if os.path.exists(f) else 0,
        reverse=True
    )
    total_clips = len(video_files)
    
    sampling_desc = f"{fps_sample} FPS (every {1.0/fps_sample:.1f}s)" if fps_sample else "2.0 FPS (every 0.5s)"
    print(f"\n==========================================================", flush=True)
    print(f"HIGH-DENSITY STORYBOOK EXTRACTION ({total_clips} clips | Largest to Smallest)", flush=True)
    print(f"Target Aspect: {aspect} | Grid Density: {density} (up to 48 cells) | Cadence: {sampling_desc}", flush=True)
    print(f"Target folder: '{keyframes_dir}' | Workers: {workers}", flush=True)
    print(f"Extraction Order (Largest to Smallest):", flush=True)
    for q_i, q_f in enumerate(video_files, 1):
        sz_mb = (os.path.getsize(q_f) / (1024 * 1024)) if os.path.exists(q_f) else 0.0
        print(f"  #{q_i:02d} {os.path.basename(q_f)} ({sz_mb:.1f} MB)", flush=True)
    print(f"==========================================================", flush=True)
    
    clip_entries = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(process_single_clip_storyboard, clip_path, idx, keyframes_dir, min_aesthetic_score, aspect, chunk_duration, fps_sample, adaptive_fps, density): idx
            for idx, clip_path in enumerate(video_files, 1)
        }
        for future in as_completed(future_map):
            idx = future_map[future]
            res = future.result()
            if res:
                clip_entries[idx] = res
                n_peaks = len(res.get("candidate_peaks", []))
                n_sheets = len(res.get("storyboard_images", []))
                sz_mb = res.get("file_size_mb", 0.0)
                print(f"  [{idx}/{total_clips}] Processed '{res['basename']}' ({sz_mb:.1f} MB) -> {n_sheets} page(s), {n_peaks} windows", flush=True)

    # Sort entries deterministically by sequence_id
    ordered_clips = [clip_entries[i] for i in sorted(clip_entries.keys())]
    
    # Generate Project Overview Master Sheet in Target Aspect Ratio
    overview_sheet_path = generate_project_overview_sheet(ordered_clips, keyframes_dir, aspect=aspect)
    if overview_sheet_path:
        print(f"\n[Keyframe Extractor] Master Project Overview Sheet ({aspect}) generated: {os.path.abspath(overview_sheet_path)}", flush=True)
        
    manifest = {
        "project_dir": os.path.abspath(input_dir),
        "target_aspect": aspect,
        "chunk_duration_sec": chunk_duration,
        "total_clips": len(ordered_clips),
        "project_overview_sheet": os.path.abspath(overview_sheet_path) if overview_sheet_path else None,
        "clips": [
            {k: v for k, v in c.items() if k != "hero_frame"}
            for c in ordered_clips
        ]
    }
    
    manifest_path = os.path.join(ai_edits_dir, "keyframe_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        
    print(f"[Keyframe Extractor] Keyframe manifest saved to: {os.path.abspath(manifest_path)}", flush=True)

    # Generate Human-Readable Camera Metadata Report
    generate_camera_metadata_report(ordered_clips, ai_edits_dir)

    return manifest_path, manifest

def generate_camera_metadata_report(ordered_clips, output_dir):
    """
    Generates a Markdown table summarizing exact camera hardware, lens details,
    bit depth, color space, transfer function, and HDR status for all clips.
    """
    lines = [
        "# 📷 Camera Hardware & Video Stream Metadata Report",
        "",
        f"> **Total Clips Analyzed**: {len(ordered_clips)}  ",
        f"> **Generated On**: Video Editor Core Perception Engine",
        "",
        "| # | Filename | Device Model | Lens / Sensor | Resolution & FPS | Depth & Range | Color Primaries / TRC | DaVinci CST Input |",
        "| :-: | :--- | :--- | :--- | :-: | :-: | :-: | :--- |"
    ]
    for idx, c in enumerate(ordered_clips, 1):
        m = c.get("stream_metadata", {})
        hw = c.get("hardware_profile", {})
        fname = c.get("basename", "")
        dev = m.get("device_model") or hw.get("device_model") or "Generic"
        lens = m.get("lens_info") or "—"
        res_fps = f"{c.get('resolution', '')} @ {c.get('fps', 0):.1f}fps"
        depth_hdr = f"{m.get('bit_depth', '8-bit')} " + ("🔥 HDR" if m.get('is_hdr') else "SDR")
        cs_trc = f"{m.get('color_primaries', 'bt709')} / {m.get('color_transfer', 'bt709')}"
        cst = f"{hw.get('input_color_space', 'Rec.709')} / {hw.get('input_gamma', 'Rec.709')}"
        lines.append(f"| {idx:02d} | `{fname}` | **{dev}** | {lens} | {res_fps} | {depth_hdr} | {cs_trc} | `{cst}` |")

    # Clip Audio & Take Quality Audit
    lines.extend([
        "",
        "---",
        "",
        "## 🎙️ Clip Audio & Take Quality Audit",
        "",
        "> **Editorial Rule**: Pure visual B-roll (0% speech) is scored 100% on visual aesthetics and NEVER penalized. Spoken audio provides context, usable dialogue windows, and false-start/blooper rejection.",
        "",
        "| # | Filename | Take Status | Speech Sec | Usable Window | Editorial Direction |",
        "| :-: | :--- | :--- | :-: | :-: | :--- |"
    ])
    for idx, c in enumerate(ordered_clips, 1):
        fname = c.get("basename", "")
        actx = c.get("audio_context", {})
        status = actx.get("take_status", "pure_visual_broll")
        icon = "🌟" if status == "hero_take" else ("🔄" if status == "hero_take_with_restart" else ("⚠️" if status == "aborted_take" else "📹"))
        speech_dur = f"{actx.get('total_speech_sec', 0.0):.1f}s"
        window = f"`{actx.get('usable_in_sec', 0.0)}s - {actx.get('usable_out_sec', 0.0)}s`"
        notes = actx.get("editorial_notes", "—")
        lines.append(f"| {idx:02d} | `{fname}` | {icon} **{status.upper()}** | {speech_dur} | {window} | {notes} |")
        
    report_path = os.path.join(output_dir, "camera_metadata_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[Keyframe Extractor] Camera metadata report saved to: {os.path.abspath(report_path)}", flush=True)
    return report_path

