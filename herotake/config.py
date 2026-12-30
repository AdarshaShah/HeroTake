import os
import shutil
import sys

# Locate FFmpeg and FFprobe binaries
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
WINGET_PACKAGES_DIR = os.path.join(LOCALAPPDATA, "Microsoft", "WinGet", "Packages") if LOCALAPPDATA else os.path.join(os.path.expanduser("~"), "AppData", "Local", "Microsoft", "WinGet", "Packages")

def find_binary(binary_name):
    # Check PATH first
    path_bin = shutil.which(binary_name)
    if path_bin:
        return path_bin
    
    # Check winget packages directory dynamically
    if os.path.exists(WINGET_PACKAGES_DIR):
        import glob
        matches = glob.glob(os.path.join(WINGET_PACKAGES_DIR, "Gyan.FFmpeg*", "*full_build*", "bin", f"{binary_name}.exe"))
        if matches and os.path.exists(matches[0]):
            return matches[0]
        matches = glob.glob(os.path.join(WINGET_PACKAGES_DIR, "**", f"{binary_name}.exe"), recursive=True)
        if matches and os.path.exists(matches[0]):
            return matches[0]
        
    return binary_name

FFMPEG_PATH = find_binary("ffmpeg")
FFPROBE_PATH = find_binary("ffprobe")

def get_output_dir(input_dir, output_dir=None):
    """
    Returns the unified single project folder (<Project_Dir>/).
    Raw camera clips live inside <Project_Dir>/raw_clips/ (purge-ready),
    while all AI-generated assets (dashboards, scripts, overlays, FCPXML, Deliveries/)
    live directly in <Project_Dir>/.
    """
    if output_dir:
        out = os.path.abspath(output_dir)
        os.makedirs(out, exist_ok=True)
        os.makedirs(os.path.join(out, "Deliveries"), exist_ok=True)
        return out

    input_dir = os.path.abspath(input_dir)
    norm_name = os.path.basename(os.path.normpath(input_dir)).lower()
    if norm_name in ("raw_clips", "raw clips", "ai_edits", "ai_projects"):
        out = os.path.dirname(input_dir)
    else:
        out = input_dir

    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(out, "Deliveries"), exist_ok=True)
    return out


def organize_raw_clips_dir(project_dir):
    """
    Ensures raw camera clips (.mp4/.mov) at the root of <Project_Dir>/ are moved
    into <Project_Dir>/raw_clips/ so the project root stays clean for AI assets.
    Series-aware: if called inside episodes/<EP> or point_videos/<slug>, returns
    the shared series root raw_clips/ without creating a duplicate subfolder.
    """
    project_dir = os.path.abspath(project_dir)
    try:
        from .series_manager import resolve_series_context
        ctx = resolve_series_context(project_dir)
        if ctx["is_series_child"]:
            return ctx["raw_clips_dir"]
    except Exception:
        pass
    raw_dir = os.path.join(project_dir, "raw_clips")
    os.makedirs(raw_dir, exist_ok=True)
    for fname in os.listdir(project_dir):
        fpath = os.path.join(project_dir, fname)
        if not os.path.isfile(fpath):
            continue
        low = fname.lower()
        if low.endswith((".mp4", ".mov")) and not low.startswith(("master_", "temp_", "full_preview", ".")):
            dest = os.path.join(raw_dir, fname)
            if not os.path.exists(dest):
                shutil.move(fpath, dest)
    return raw_dir

# Standard aspect ratio scaling and canvas padding filter (legacy default)
SCALE_PAD_FILTER = "scale=w=1080:h=1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black"

def get_scale_filter(aspect="9:16", vertical_mode="blur"):
    """
    Returns the appropriate FFmpeg video scaling filter string based on aspect ratio and vertical mode.
    """
    if aspect == "9:16":
        if vertical_mode == "crop":
            return "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
        elif vertical_mode == "blur":
            return "split[main][bg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:10[blurred];[main]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[blurred][fg]overlay=(W-w)/2:(H-h)/2"
        else:
            return "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black"
    else:
        # 16:9 Landscape Widescreen
        return "scale=w=1920:h=1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black"

import subprocess

# Default Encoding & Quality Configuration (Accelerated for Intel Iris Xe / Tiger Lake)
_QSV_CHECKED = None
_QSV_AVAILABLE = False

def is_qsv_available():
    """
    Probes FFmpeg to check if Intel Quick Sync Video (hevc_qsv) is functional on this machine.
    """
    global _QSV_CHECKED, _QSV_AVAILABLE
    if _QSV_CHECKED is not None:
        return _QSV_AVAILABLE
        
    try:
        cmd = [
            FFMPEG_PATH, '-v', 'quiet',
            '-f', 'lavfi', '-i', 'testsrc=duration=0.1:size=1280x720:rate=30',
            '-c:v', 'hevc_qsv',
            '-global_quality', '20',
            '-f', 'null', '-'
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=5)
        _QSV_AVAILABLE = (res.returncode == 0)
    except Exception:
        _QSV_AVAILABLE = False
        
    _QSV_CHECKED = True
    return _QSV_AVAILABLE

DEFAULT_CONFIG = {
    "subfolder_name": "raw_clips",
    "aspect": "9:16",
    "vertical_mode": "blur",
    "target_resolution": (720, 1280),    # 720x1280 @ 60fps Laptop_IrisXe_FastVertical_60fps standard
    "timeline_res": "720p",
    "sampling_fps": 4.0,                # 4 FPS (250ms cadence) standard for micro-expression capture
    "sample_interval": 0.25,            # 250ms sample interval
    "storybook_density": "ultra",       # 96 cells per page = 24.0s @ 4 FPS
    "storybook_target_cells": 96,       # 96 snapshots per sheet (8x12 portrait, 6x16 landscape)
    "max_analysis_workers": 4,          # Optimized for 4-core / 8-thread Intel Core i7-1185G7 (1 worker per physical core)
    "max_render_workers": 2,            # Optimized for Intel Iris Xe dual-VDBOX QSV hardware encoding pipelines
    # Hardware Acceleration Configuration (Intel Quick Sync Video)
    "use_qsv": True,
    "hwaccel": "d3d11va",
    "hwaccel_decoding": True,           # Hardware GPU input stream decoding
    "video_codec": "hevc_qsv",           # Intel Quick Sync 10-bit HDR / HEVC hardware encoder
    "video_codec_sdr": "h264_qsv",       # Intel Quick Sync 8-bit SDR hardware encoder
    "video_codec_fallback": "libx265",   # CPU fallback if QSV unavailable
    "video_codec_sdr_fallback": "libx264",
    "qsv_global_quality": 20,            # QSV ICQ quality level (18-22 is visually lossless, lower is better)
    "qsv_preset": "medium",              # QSV speed/quality preset: medium / fast / veryfast
    "crf": 18,
    "preset": "fast",
    "pixel_format": "p010le",            # Native 10-bit HDR format for Intel QSV
    "pixel_format_sdr": "nv12",          # Native 8-bit SDR format for Intel QSV
    "pixel_format_software": "yuv420p10le",
    "color_primaries": "bt2020",
    "color_trc": "smpte2084",
    "colorspace": "bt2020nc",
    "sdr_npl": 300,  # SDR-to-HDR nominal peak luminance scaling (nits)
    "audio_codec": "aac",
    "audio_bitrate": "256k",
    "audio_target_lufs": -16,
    "audio_target_tp": -1.5,
    "audio_target_lra": 11,
    "bgm_ducking_db": -18, # BGM volume ducking level in dB when speech/clip audio is present
    "default_transition_duration": 0.5, # seconds
    "default_transition_type": "fade",  # Soft, seamless crossfade
    # Clip Selection & Duration Configuration (YouTube Shorts & Social Retention Standard: 24.0s - 27.0s)
    "target_duration": 26.5,              # Default 26.500s (1590 frames @ 60fps) for >105% APV & loop retention
    "hook_max_duration": 1.8,             # Split Hook Shot 1: Capped at 1.8s to defeat the 2s swipe cliff
    "hook_context_max_duration": 2.2,     # Split Hook Shot 2: Spatial scale reveal
    "min_segment_duration": 1.0,          # Snappy kinetic pacing
    "max_segment_duration": 2.5,          # Eliminates sluggish 4-5s cuts that drop viewer retention
    "pattern_interrupt_sec": 12.0,        # Attention reset to stop 14s AVD drop-off
    "min_aesthetic_score": 80.0,
    "skip_color_correction": True,
    "skip_combine": True,
    "keep_segments": True,
    "color_correction_eq": "eq=contrast=1.18:saturation=1.25:gamma=1.04"
}

def format_progress_bar(current, total, width=20, fill='=', empty='-'):
    """
    Returns a console-safe visual progress bar string: [==========----------]  50.0% (5/10)
    """
    pct = (current / total) * 100.0 if total > 0 else 0.0
    filled = int(width * current // total) if total > 0 else 0
    bar = fill * filled + empty * (width - filled)
    return f"[{bar}] {pct:5.1f}% ({current}/{total})"

def format_eta(elapsed, current, total):
    """
    Calculates elapsed time and estimated time remaining (ETA).
    """
    if current <= 0:
        return f"Elapsed: {elapsed:.1f}s"
    rate = elapsed / current
    eta = max(0.0, (total - current) * rate)
    return f"Elapsed: {elapsed:.1f}s | ETA: {eta:.1f}s"


def get_npx_cmd():
    """Returns the platform-safe npx executable (`npx.cmd` on Windows)."""
    if os.name == "nt":
        return shutil.which("npx.cmd") or shutil.which("npx")
    return shutil.which("npx")


def get_hf_env():
    """Returns process env with HyperFrames telemetry disabled."""
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    return env




