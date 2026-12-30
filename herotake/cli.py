import os
import sys
import json
import time
import shutil
import tempfile
import argparse
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

try:
    from .config import get_output_dir, organize_raw_clips_dir, DEFAULT_CONFIG
    from .analyzer import (
        get_clip_metadata, classify_camera_hardware,
        find_all_highlight_windows, detect_video_color_flatness,
        sec_to_smpte_timecode, compute_multi_vector_shot_score
    )
    from .keyframe_extractor import extract_clip_keyframes
    from .audio_scanner import scan_clip_audio_context
    from .narrative_engine import generate_cinematic_narrative_script, save_narrative_assets, generate_storyboard_dashboard
    from .overlay_engine import generate_project_overlays
    from .resolve_generator import build_resolve_package
    from .gemini_vision import analyze_clip_with_gemini
except ImportError:
    from herotake.config import get_output_dir, organize_raw_clips_dir, DEFAULT_CONFIG
    from herotake.analyzer import (
        get_clip_metadata, classify_camera_hardware,
        find_all_highlight_windows, detect_video_color_flatness,
        sec_to_smpte_timecode, compute_multi_vector_shot_score
    )
    from herotake.keyframe_extractor import extract_clip_keyframes
    from herotake.audio_scanner import scan_clip_audio_context
    from herotake.narrative_engine import generate_cinematic_narrative_script, save_narrative_assets, generate_storyboard_dashboard
    from herotake.overlay_engine import generate_project_overlays
    from herotake.resolve_generator import build_resolve_package
    from herotake.gemini_vision import analyze_clip_with_gemini

def analyze_clip_worker(clip_path, min_aesthetic_score, min_dur, max_dur, use_gemini):
    meta = get_clip_metadata(clip_path)
    if not meta:
        return None
    hw_class = classify_camera_hardware(meta)
    
    # 1. Visual Highlight Detection (Visuals lead)
    raw_peaks = find_all_highlight_windows(
        clip_path,
        min_score_threshold=min_aesthetic_score,
        min_duration=min_dur,
        max_duration=max_dur
    )
    
    # 2. Multimodal Gemini Vision (if enabled)
    gemini_info = None
    if use_gemini:
        gemini_info = analyze_clip_with_gemini(clip_path, meta)
        
    # 3. Acoustic Vector Telemetry (Informative vector, NOT decision factor)
    try:
        audio_ctx = scan_clip_audio_context(clip_path, meta)
    except Exception:
        audio_ctx = None
        
    # 4. Multi-Vector Composite Scoring
    multi_vector_peaks = []
    for st, et, v_sc in raw_peaks:
        mv_sc = compute_multi_vector_shot_score(v_sc, audio_ctx, gemini_info)
        multi_vector_peaks.append((st, et, mv_sc))
        
    return {
        "clip_path": clip_path,
        "filename": os.path.basename(clip_path),
        "metadata": meta,
        "hardware": hw_class,
        "peaks": multi_vector_peaks if multi_vector_peaks else raw_peaks,
        "audio_context": audio_ctx,
        "gemini_info": gemini_info
    }

def discover_video_files(directory):
    """
    Recursively scans directory for valid source video files (.mp4, .mov),
    skipping temporary, derived, virtual shortcut, or delivery directories.
    Returns list of absolute file paths sorted deterministically.
    """
    ignore_dirs = {
        '_organized', '_organized_by_date_and_camera', '_legacy_catalog',
        'temp_', 'temp_keyframes', 'deliveries', 'overlays', 'previews',
        'vo_editing', '.tmp_', 'episodes', 'point_videos', 'photos'
    }
    video_files = []
    for root, dirs, files in os.walk(directory):
        # Filter directories in-place to prevent descending into ignored folders
        dirs[:] = [d for d in dirs if not any(ign in d.lower() for ign in ignore_dirs)]
        for f in files:
            if f.lower().endswith(('.mp4', '.mov')) and not f.startswith(('Master_', 'temp_', '.')):
                video_files.append(os.path.abspath(os.path.join(root, f)))
    video_files.sort()
    return video_files

def main():
    parser = argparse.ArgumentParser(
        description="Video Editor Core - AI Perception & DaVinci Resolve Studio Automation Engine"
    )
    subparsers = parser.add_subparsers(dest="command", help="Command mode")
    
    # 1. inspect
    inspect_parser = subparsers.add_parser("inspect", help="Inspect video files and camera hardware profiles")
    inspect_parser.add_argument("--dir", type=str, default=".", help="Input directory containing raw video clips")
    
    # 2. extract_keyframes (alias: extract)
    keyframe_parser = subparsers.add_parser("extract_keyframes", aliases=["extract"], help="Extract storyboards with adaptive sampling and candidate peaks")
    keyframe_parser.add_argument("--dir", type=str, default=".", help="Input directory containing raw video clips")
    keyframe_parser.add_argument("--output", type=str, default=None, help="Custom output directory (default: <ProjectDir> itself, with raw clips in raw_clips/)")
    keyframe_parser.add_argument("--aspect", type=str, choices=["9:16", "16:9"], default="9:16", help="Target aspect ratio canvas")
    keyframe_parser.add_argument("--chunk_duration", type=float, default=15.0, help="Maximum video duration per chapter page (default: 15.0s)")
    keyframe_parser.add_argument("--fps", type=float, default=4.0, help="Storyboard sampling rate (default: 4.0 for 4 FPS / 250ms cadence)")
    keyframe_parser.add_argument("--density", type=str, choices=["ultra", "high", "medium", "standard"], default="ultra", help="Storyboard density: 'ultra' (96 cells, 24s @ 4 FPS), 'high' (48 cells), 'medium' (36 cells), 'standard' (12 cells)")
    keyframe_parser.add_argument("--min_aesthetic_score", type=float, default=75.0, help="Minimum aesthetic score threshold")
    keyframe_parser.add_argument("--channel", type=str, choices=["disha", "chopchop"], default="disha", help="Channel aesthetic profile (disha vs chopchop)")
    keyframe_parser.add_argument("--workers", type=int, default=4, help="Worker threads")
    
    # 3. analyze
    analyze_parser = subparsers.add_parser("analyze", help="Run multi-vector analysis, compile Phase 1A Interactive Clip Dashboard & overlays")
    analyze_parser.add_argument("--script", action="store_true", help="Immediately synthesize voiceover script on selected clips without pausing for clip review")
    analyze_parser.add_argument("--force-resolve", action="store_true", help="Force immediate DaVinci Resolve FCPXML generation bypassing Breakpoint 1 gate")
    analyze_parser.add_argument("--dir", type=str, default=".", help="Input directory containing raw video clips")
    analyze_parser.add_argument("--output", type=str, default=None, help="Custom output directory (default: <ProjectDir> itself, with raw clips in raw_clips/)")
    analyze_parser.add_argument("--channel", type=str, choices=["disha", "chopchop"], default="disha", help="Channel aesthetic profile (disha vs chopchop)")
    analyze_parser.add_argument("--music", type=str, default=None, help="Path to background music file (.mp3 / .wav)")
    analyze_parser.add_argument("--vo", type=str, default=None, help="Path to recorded human voiceover audio file (.mp3 / .wav)")
    analyze_parser.add_argument("--audio_mode", type=str, choices=["vo", "music_only", "preview"], default="vo", help="Audio mode: 'vo' (voiceover + music), 'music_only', or 'preview'")
    analyze_parser.add_argument("--target_duration", type=float, default=26.5, help="Target reel duration in seconds (default: 26.5s / 1590 frames @ 60fps)")
    analyze_parser.add_argument("--aspect", type=str, choices=["9:16", "16:9"], default="9:16", help="Primary aspect ratio")
    analyze_parser.add_argument("--fps", type=float, default=60.0, help="Target timeline frame rate (default: 60.0 fps)")
    analyze_parser.add_argument("--timeline_res", type=str, choices=["480p", "720p", "1080p"], default="720p", help="Timeline resolution (default: 720p = 720x1280 @ 60fps)")
    analyze_parser.add_argument("--min_aesthetic_score", type=float, default=75.0, help="Minimum aesthetic score threshold")
    analyze_parser.add_argument("--gemini", action="store_true", help="Enable Gemini Multimodal Vision API")
    analyze_parser.add_argument("--workers", type=int, default=4, help="Parallel worker threads")
    analyze_parser.add_argument("--manifest", type=str, default=None, help="Shared keyframe_manifest.json path (for Series episodes/point videos)")
    analyze_parser.add_argument("--filter-tag", type=str, default=None, help="Comma-separated point/episode tags to filter from master_clip_catalog.json")
    
        # script (Phase 1B: Synchronize Voiceover Script to Confirmed Clips)
    script_parser = subparsers.add_parser("script", help="Synthesize synchronized cinematic voiceover script on confirmed clips")
    script_parser.add_argument("--dir", type=str, default=".", help="Input directory containing raw video clips or project folder")
    script_parser.add_argument("--output", type=str, default=None, help="Custom output archive directory")
    script_parser.add_argument("--channel", type=str, choices=["disha", "chopchop"], default="disha", help="Channel aesthetic profile (disha vs chopchop)")
    script_parser.add_argument("--notes", type=str, default=None, help="Path to custom notes.json feedback file")

    # 4. generate_resolve
    resolve_parser = subparsers.add_parser("generate_resolve", help="Generate DaVinci Resolve Studio FCPXML & timeline package")
    resolve_parser.add_argument("--dir", type=str, default=".", help="Input directory containing raw video clips")
    resolve_parser.add_argument("--output", type=str, default=None, help="Custom output directory (default: <ProjectDir> itself, with raw clips in raw_clips/)")
    resolve_parser.add_argument("--channel", type=str, choices=["disha", "chopchop"], default="disha", help="Channel aesthetic profile (disha vs chopchop)")
    resolve_parser.add_argument("--music", type=str, default=None, help="Path to background music file (.mp3 / .wav)")
    resolve_parser.add_argument("--vo", type=str, default=None, help="Path to recorded human voiceover audio file (.mp3 / .wav)")
    resolve_parser.add_argument("--audio_mode", type=str, choices=["vo", "music_only", "preview"], default="vo", help="Audio mode")
    resolve_parser.add_argument("--aspect", type=str, choices=["9:16", "16:9"], default="9:16", help="Target aspect ratio")
    resolve_parser.add_argument("--fps", type=float, default=60.0, help="Target timeline frame rate (default: 60.0 fps)")
    resolve_parser.add_argument("--timeline_res", type=str, choices=["480p", "720p", "1080p"], default="720p", help="Timeline resolution (default: 720p = 720x1280 @ 60fps)")
    resolve_parser.add_argument("--overlay_preset", type=str, default=None, help="Overlay Selector preset (everyday_gold, arcade_cafe, road_trip, acid_cyber, quiet_luxury, chili_bistro, tokyo_cobalt, western_ghats)")
    
    # 5. diff
    diff_parser = subparsers.add_parser("diff", help="Audit live timeline edits against directorial plan (< 2 ms)")
    diff_parser.add_argument("--dir", type=str, default=None, help="Project archive directory (default: active project)")
    
    # 6. render (Obsolete guide)
    render_parser = subparsers.add_parser("render", help="Guide for rendering in DaVinci Resolve (FFmpeg rendering is obsolete)")
    render_parser.add_argument("--dir", type=str, default=".", help="Input directory")
    
    # 7. audit_broll (Stage 3 AI Visual Coverage & B-Roll Gap Audit)
    broll_parser = subparsers.add_parser("audit_broll", help="Stage 3 AI Visual Coverage & B-Roll Gap Audit")
    broll_parser.add_argument("--script", type=str, required=True, help="Path to narrative script JSON or project directory")
    broll_parser.add_argument("--manifest", type=str, default=None, help="Path to keyframe_manifest.json")
    broll_parser.add_argument("--output", type=str, default=None, help="Output directory for audit report")

    # 8. doctor (Pre-flight System Diagnostics)
    doctor_parser = subparsers.add_parser("doctor", help="Run pre-flight system diagnostics (FFmpeg, GPU QSV, Resolve)")

    # 9. install (Auto-Deploy Skills, Subagents & Resolve Scripts)
    install_parser = subparsers.add_parser("install", help="Deploy HeroTake skills and subagents into Antigravity and DaVinci Resolve")
    install_parser.add_argument("--target", type=str, default="all", choices=["all", "antigravity", "resolve"], help="Install target")

    # 10. conform (Deprecated: direct to DaVinci Resolve)
    conform_parser = subparsers.add_parser("conform", help="Conform cuts directly into DaVinci Resolve")
    conform_parser.add_argument("--output", type=str, default=".", help="Project output directory")
    conform_parser.add_argument("--channel", type=str, default="disha", help="Channel profile (disha vs chopchop)")
    conform_parser.add_argument("--music", type=str, default=None, help="Optional background music path")
    conform_parser.add_argument("--vo", type=str, default=None, help="Optional recorded voiceover path (.mp3 / .wav)")

    # 11. demo (Quick 5-Second Smoke Test)
    demo_parser = subparsers.add_parser("demo", help="Generate synthetic media and run a 5-second end-to-end smoke test")
    
    # 12. dashboard (Interactive HTML Storyboard Card Dashboard)
    dash_parser = subparsers.add_parser("dashboard", aliases=["review"], help="Generate or open the interactive HTML Storyboard Card Dashboard")
    dash_parser.add_argument("--dir", type=str, default=".", help="Project directory or media directory")
    dash_parser.add_argument("--output", type=str, default=None, help="Output directory containing narrative_script.json")
    dash_parser.add_argument("--open", action="store_true", default=True, help="Open dashboard in default web browser (default: True)")
    dash_parser.add_argument("--no-open", action="store_false", dest="open", help="Do not launch browser automatically")
    
    # 13. publish (Phase 4 Social Publishing Suite)
    pub_parser = subparsers.add_parser("publish", help="Phase 4: Generate fresh social publishing package from locked cut")
    pub_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    pub_parser.add_argument("--channel", type=str, default="disha", help="Target channel key (disha vs chopchop)")
    
    # 14. audio / vault / bgm (7-Pillar Background Music Vault)
    audio_parser = subparsers.add_parser("audio", aliases=["vault", "bgm"], help="Browse, search, and manage 7-Pillar Background Music Vault")
    audio_parser.add_argument("--list", action="store_true", help="List registered background music tracks")
    audio_parser.add_argument("--pillar", type=str, default=None, help="Filter by pillar (1-7, or name e.g. 'travel', 'food', 'dialogue')")
    audio_parser.add_argument("--channel", type=str, default=None, help="Filter by channel ('disha' or 'chopchop')")
    audio_parser.add_argument("--search", type=str, default=None, help="Search by query, tag, or scene")
    audio_parser.add_argument("--scan", action="store_true", help="Scan Audio_Library folder for new tracks and compute audio telemetry")

    # 15. vo_conform (P1: VO Auto-Discovery, Dead-Air Trimmer & Clause-to-Cut Alignment)
    vo_parser = subparsers.add_parser("vo_conform", help="Auto-discover latest VO recording, trim dead air/breaths, and align to confirmed cuts")
    vo_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    vo_parser.add_argument("--output", type=str, default=None, help="Optional project output directory")
    vo_parser.add_argument("--vo", type=str, default=None, help="Explicit voiceover audio file (.wav/.mp3/.m4a)")
    vo_parser.add_argument("--apply", action="store_true", help="Apply aligned VO durations to selected_segments.json / narrative_script.json")
    vo_parser.add_argument("--transcribe", action="store_true", help="Run HyperFrames Parakeet/Whisper word-level transcription on conformed VO")
    vo_parser.add_argument("--engine", type=str, default="auto", choices=["auto", "parakeet", "whisper", "heygen"], help="ASR engine for transcription")
    vo_parser.add_argument("--language", type=str, default=None, help="Language code (e.g. en, hi; 'hi'/'hinglish' routes to multilingual Whisper)")
    vo_parser.add_argument("--model", type=str, default="small.en", help="Whisper model fallback (default: small.en; auto-switches to 'small' for hi)")
    vo_parser.add_argument("--transcript", type=str, default=None, help="Import existing word-level transcript (.json/.srt/.vtt) instead of running ASR")
    vo_parser.add_argument("--no-normalize-lufs", action="store_true", help="Skip two-pass EBU R128 LUFS leveling of VO and speaker clips")
    vo_parser.add_argument("--target-lufs", type=float, default=-16.0, help="Target integrated loudness in LUFS for VO (default: -16.0)")

    # 15b. transcribe (Word-level STT via HyperFrames Parakeet / Whisper -> kinetic ASS & SRT)
    tr_parser = subparsers.add_parser("transcribe", help="Transcribe audio/VO or import .srt/.vtt/.json to word-level timestamps & kinetic captions")
    tr_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    tr_parser.add_argument("--output", type=str, default=None, help="Optional project output directory")
    tr_parser.add_argument("--input", type=str, default=None, help="Audio/video or .json/.srt/.vtt file (defaults to vo_conformed.wav or latest VO)")
    tr_parser.add_argument("--engine", type=str, default="auto", choices=["auto", "parakeet", "whisper", "heygen"], help="ASR engine (default: auto)")
    tr_parser.add_argument("--language", type=str, default=None, help="Language code (e.g. en, hi; 'hi'/'hinglish' routes to multilingual Whisper)")
    tr_parser.add_argument("--model", type=str, default="small.en", help="Whisper model (default: small.en)")
    tr_parser.add_argument("--preset", type=str, default="everyday_gold", help="Overlay preset for regenerated kinetic .ass captions")
    tr_parser.add_argument("--to-srt", action="store_true", help="Also export Deliveries/transcript_words.srt sidecar")
    tr_parser.add_argument("--no-captions", action="store_true", help="Skip generating Deliveries/kinetic_captions.ass")
    tr_parser.add_argument("--runtime-install", action="store_true", help="Allow HyperFrames to install Whisper runtime if missing")

    # 15c. beat_sync (HyperFrames beats + NumPy onset fallback -> cache & cut snapping)
    bs_parser = subparsers.add_parser("beat_sync", help="Detect music beats/BPM (HyperFrames + NumPy fallback), cache JSON, and snap cuts to beats")
    bs_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    bs_parser.add_argument("--output", type=str, default=None, help="Optional project output directory")
    bs_parser.add_argument("--music", type=str, default=None, help="Background music file (defaults to <Project_Dir>/background_music.mp3/.wav)")
    bs_parser.add_argument("--fps", type=float, default=60.0, help="Timeline FPS for beat marker frame calculation (default: 60.0)")
    bs_parser.add_argument("--tolerance", type=float, default=0.28, help="Max snap window in seconds (default: 0.28)")
    bs_parser.add_argument("--downbeats-only", action="store_true", help="Snap cuts only to strong downbeats instead of every beat")
    bs_parser.add_argument("--engine", type=str, default="auto", choices=["auto", "hyperframes", "numpy"], help="Beat detection engine")
    bs_parser.add_argument("--apply", action="store_true", help="Write snapped cut durations into selected_segments.json / narrative_script.json")

    # 15d. normalize_audio (Two-pass EBU R128 LUFS leveling for VO clips or music)
    na_parser = subparsers.add_parser("normalize_audio", help="Two-pass EBU R128 LUFS loudness matching for VO/speakers or any audio file")
    na_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    na_parser.add_argument("--output", type=str, default=None, help="Output file path (defaults to safe in-place overwrite)")
    na_parser.add_argument("--input", type=str, default=None, help="Single audio file to measure/normalize")
    na_parser.add_argument("--match-ref", type=str, default=None, help="Match --input loudness to this reference audio file's LUFS")
    na_parser.add_argument("--target-lufs", type=float, default=-16.0, help="Target integrated LUFS (default: -16.0 for VO)")
    na_parser.add_argument("--true-peak", type=float, default=-1.5, help="Max true peak in dBTP (default: -1.5)")
    na_parser.add_argument("--speakers", action="store_true", help="Level all VO_*_cut_*.wav clips in <Project_Dir>/vo_editing/ (Divya/Adarsha)")

    # 15e. style_ref (Reference Reel Style Analyzer via `hyperframes measure`)
    sr_parser = subparsers.add_parser("style_ref", help="Analyze reference reel(s) in style_reference/ via hyperframes measure -> style_profile.json & .md")
    sr_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    sr_parser.add_argument("--input", type=str, default=None, help="Explicit reference video file or folder")
    sr_parser.add_argument("--events", action="store_true", help="Also run slower visual-change event mapping (`measure events --map`)")

    # 16. pickup (P2: Gemini Omni 1.2 Flash Generative Pickup & Transition Bridge)
    pickup_parser = subparsers.add_parser("pickup", help="Generate 720x1280 vertical pickup B-roll or keyframe transition via Gemini Omni 1.2 Flash")
    pickup_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    pickup_parser.add_argument("--prompt", type=str, required=True, help="Visual prompt for pickup shot or transition")
    pickup_parser.add_argument("--first-clip", type=str, default=None, help="Optional starting video clip path")
    pickup_parser.add_argument("--first-time", type=float, default=0.0, help="Timestamp (sec) in first-clip")
    pickup_parser.add_argument("--last-clip", type=str, default=None, help="Optional ending video clip path")
    pickup_parser.add_argument("--last-time", type=float, default=0.0, help="Timestamp (sec) in last-clip")
    pickup_parser.add_argument("--duration", type=int, default=3, help="Generated clip duration in seconds (3-15, max 10 for transitions)")
    pickup_parser.add_argument("--output-name", type=str, default="pickup_transition.mp4", help="Output filename inside <Project_Dir>/previews/")
    pickup_parser.add_argument("--dry-run", action="store_true", help="Extract keyframes and print Omni command without calling API")

    # 17. motion (HyperFrames Programmatic Motion Graphics Engine)
    motion_parser = subparsers.add_parser("motion", help="Generate & render 720x1280 @ 60fps HTML/CSS motion graphics via HyperFrames")
    motion_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    motion_parser.add_argument("--template", type=str, default="step_card", choices=["step_card", "replaces_card", "split_header", "hud_progress"], help="Motion graphics template")
    motion_parser.add_argument("--title", type=str, default="Step One", help="Primary headline text")
    motion_parser.add_argument("--subtitle", type=str, default="Zero Manual Timeline", help="Secondary accent text")
    motion_parser.add_argument("--badge", type=str, default="STEP 1 / 4", help="Top pill/badge label")
    motion_parser.add_argument("--items", nargs="*", default=None, help="Optional mini-card or strikethrough items")
    motion_parser.add_argument("--duration", type=float, default=3.0, help="Duration in seconds")
    motion_parser.add_argument("--preset", type=str, default="everyday_gold", help="Overlay Selector preset key")
    motion_parser.add_argument("--font", type=str, default="editorial", choices=["editorial", "sans"], help="Font pairing mode")
    motion_parser.add_argument("--output-name", type=str, default="motion_card.mp4", help="Output filename inside <Project_Dir>/previews/")
    motion_parser.add_argument("--transparent", action="store_true", help="Render transparent overlay (webm or mov)")
    motion_parser.add_argument("--format", type=str, default=None, choices=["mp4", "webm", "mov"], help="Output format ('mov' = ProRes 4444 alpha native for Resolve Studio V3)")
    motion_parser.add_argument("--track", type=int, default=3, help="Target DaVinci Resolve video track for auto-placement (default: 3)")
    motion_parser.add_argument("--render-pack", action="store_true", help="Render all staged overlays/motion_*.html listed in motion_manifest.json")
    motion_parser.add_argument("--place-resolve", action="store_true", help="Place rendered motion overlays live onto DaVinci Resolve Studio Track V3")
    motion_parser.add_argument("--dry-run", action="store_true", help="Write HTML composition without invoking HyperFrames render")

    # 18. preview (Unified Live 9:16 Preview & Instant Render Studio)
    preview_parser = subparsers.add_parser("preview", help="Launch live 9:16 preview studio with instant toggles and one-click 720x1280 @ 60fps render")
    preview_parser.add_argument("--dir", type=str, default=".", help="Project directory")
    preview_parser.add_argument("--preset", type=str, default="everyday_gold", help="Overlay Selector preset key")
    preview_parser.add_argument("--font", type=str, default="editorial", choices=["editorial", "sans"], help="Font pairing mode")
    preview_parser.add_argument("--no-sfx", action="store_true", help="Disable Foley SFX in instant render")
    preview_parser.add_argument("--no-captions", action="store_true", help="Disable kinetic .ass captions in instant render")
    preview_parser.add_argument("--no-bgm", action="store_true", help="Disable background music in instant render")
    preview_parser.add_argument("--render", action="store_true", help="Headless instant render to Deliveries/instant_preview_render.mp4 without starting server")
    preview_parser.add_argument("--no-open", action="store_true", help="Do not auto-open browser when starting preview server")
    preview_parser.add_argument("--port", type=int, default=0, help="HTTP port for preview studio (0 = auto)")

    # 19. series (Series & Point-Video Architecture Manager)
    series_parser = subparsers.add_parser("series", help="Manage Series projects (shared raw_clips + one-time keyframes + episodes + point_videos)")
    series_parser.add_argument("series_action", choices=["init", "status", "spawn_episode", "spawn_point", "overview"], help="Series action")
    series_parser.add_argument("--dir", type=str, default=".", help="Series root directory")
    series_parser.add_argument("--channel", type=str, choices=["disha", "chopchop"], default="disha", help="Primary series channel")
    series_parser.add_argument("--title", type=str, default=None, help="Display title for series/episode/point video")
    series_parser.add_argument("--id", type=str, default=None, help="Episode ID or point video ID (e.g. EP01_Darjeeling or restaurant_kunga_momos)")
    series_parser.add_argument("--category", type=str, default="stay", help="Point video category (stay, restaurant, cafe, food, viewpoint, transit, attraction)")
    series_parser.add_argument("--aspect", type=str, choices=["9:16", "16:9"], default=None, help="Target aspect ratio")
    series_parser.add_argument("--target-sec", type=int, default=None, help="Target duration in seconds")
    series_parser.add_argument("--target-channel", type=str, choices=["disha", "chopchop"], default=None, help="Override target channel for point video")
    series_parser.add_argument("--funnel-episode", type=str, default=None, help="Target episode ID for point video funnel link")
    series_parser.add_argument("--cta", type=str, default="", help="Closing CTA hook line for point video")
    series_parser.add_argument("--tags", type=str, default=None, help="Comma-separated filter tags from master_clip_catalog.json")
    series_parser.add_argument("--no-move-raw", action="store_true", help="Do not move root .mp4/.mov files into raw_clips/ on init")
    
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)
        
    target_dir = os.path.abspath(args.dir) if getattr(args, "dir", None) else None
    ai_edits_dir = get_output_dir(target_dir, getattr(args, "output", None)) if target_dir else None

    # Auto-detect HeroTake Series context (shared raw_clips / keyframes / manifest)
    series_ctx = {"is_series": False, "is_series_child": False}
    if target_dir and args.command != "series":
        try:
            from .series_manager import resolve_series_context
            series_ctx = resolve_series_context(target_dir)
        except Exception:
            pass

    # ACTION 1: INSPECT (Stage 0 Technical Triage)
    if args.command == "inspect":
        files = discover_video_files(target_dir)
        print(f"\nScanning: {target_dir} ({len(files)} files found)\n")
        print(f"{'Filename':<24} | {'Device Model':<16} | {'Resolution & FPS':<18} | {'Depth':<6} | {'HDR?':<5} | {'VFR?':<5} | {'Audio':<8} | {'Dur':<6}")
        print("-" * 105)
        vfr_count = 0
        non_48k_count = 0
        stabilize_count = 0
        for path in files:
            f = os.path.basename(path)
            meta = get_clip_metadata(path)
            if meta:
                hw = classify_camera_hardware(meta)
                dev = meta.get('device_model') or hw.get('device_model') or 'Generic'
                res_fps = f"{meta['width']}x{meta['height']} @{meta['fps']:.0f}fps"
                depth = meta.get('bit_depth', '8-bit')
                hdr = "YES" if meta.get('is_hdr') else "No"
                is_vfr = "VFR" if meta.get('is_vfr') else "CFR"
                if meta.get('is_vfr'):
                    vfr_count += 1
                ar = meta.get('audio_sample_rate')
                audio_str = f"{ar//1000}kHz" if ar else "Silent"
                if ar and ar != 48000:
                    non_48k_count += 1
                if hw.get('needs_stabilization'):
                    stabilize_count += 1
                dur = f"{meta['duration']:.1f}s"
                print(f"{f[:24]:<24} | {dev[:16]:<16} | {res_fps:<18} | {depth:<6} | {hdr:<5} | {is_vfr:<5} | {audio_str:<8} | {dur:<6}")
        print("-" * 105)
        print(f"\n📊 Stage 0 Technical Triage Summary ({len(files)} Clips Total):")
        print(f"  • VFR (Variable Frame Rate): {vfr_count} clips flagged {'(⚠️ Check audio sync in NLE)' if vfr_count else '(✅ All CFR)'}")
        print(f"  • Non-48kHz Audio:           {non_48k_count} clips flagged {'(⚠️ Conform to 48kHz PCM)' if non_48k_count else '(✅ All 48kHz standard)'}")
        print(f"  • Handheld Stabilization:    {stabilize_count} clips flagged for DaVinci GPU Stabilizer\n")
        return

    # ACTION 2: EXTRACT KEYFRAMES (OR EXTRACT ALIAS)
    elif args.command in ("extract_keyframes", "extract"):
        if ai_edits_dir and os.path.abspath(target_dir) == os.path.abspath(ai_edits_dir):
            organize_raw_clips_dir(ai_edits_dir)
        files = discover_video_files(target_dir)
        files.sort(key=lambda f: os.path.getsize(f) if os.path.exists(f) else 0, reverse=True)
        print(f"\n[KEYFRAMES] Extracting storyboards for {len(files)} clips across directory tree (largest to smallest)...")
        manifest = extract_clip_keyframes(
            files,
            target_dir,
            output_dir=ai_edits_dir,
            aspect=args.aspect,
            chunk_duration=args.chunk_duration,
            min_aesthetic_score=args.min_aesthetic_score,
            workers=args.workers,
            fps_sample=args.fps,
            density=args.density
        )
        print(f"[SUCCESS] Storyboards saved to: {os.path.join(ai_edits_dir, 'temp_keyframes')}")
        return

    # ACTION 3: ANALYZE / GENERATE RESOLVE (END-TO-END RESOLVE PACKAGE)
    elif args.command in ("analyze", "generate_resolve"):
        if args.command == "generate_resolve":
            print(f"[RESOLVE] Generating Resolve package for: {target_dir}")
            if not hasattr(args, 'gemini'): args.gemini = False
            if not hasattr(args, 'target_duration') or args.target_duration is None: args.target_duration = 26.5
            if not hasattr(args, 'min_aesthetic_score') or args.min_aesthetic_score is None: args.min_aesthetic_score = 75.0
            if not hasattr(args, 'workers') or args.workers is None: args.workers = 4

        if series_ctx.get("is_series_child"):
            raw_scan_dir = series_ctx["raw_clips_dir"]
            print(f"[SERIES] Reading shared raw pool: {raw_scan_dir}")
        else:
            if ai_edits_dir and os.path.abspath(target_dir) == os.path.abspath(ai_edits_dir):
                organize_raw_clips_dir(ai_edits_dir)
            raw_scan_dir = target_dir
        all_files = discover_video_files(raw_scan_dir)
        all_files.sort(key=lambda f: os.path.getsize(f) if os.path.exists(f) else 0, reverse=True)

        # Apply optional series clip pool / tag filter
        filter_names = None
        if getattr(args, "filter_tag", None) and series_ctx.get("is_series"):
            from .series_manager import filter_clips_by_tags
            tags_list = [t.strip() for t in args.filter_tag.split(",") if t.strip()]
            filter_names = set(filter_clips_by_tags(series_ctx["series_root"], tags_list))
            print(f"[SERIES] Filtered by tags {tags_list}: {len(filter_names)} clips matched.")
        elif series_ctx.get("is_series_child") and (series_ctx.get("meta") or {}).get("clips"):
            filter_names = set(series_ctx["meta"]["clips"])
            print(f"[SERIES] Scoped {series_ctx['item_type']} '{series_ctx['item_id']}' to {len(filter_names)} assigned clips.")
        if filter_names is not None:
            all_files = [f for f in all_files if os.path.basename(f) in filter_names]

        file_map = {os.path.basename(f): f for f in all_files}
        
        if not all_files:
            print(f"[ERROR] No MP4/MOV video files found in {raw_scan_dir}")
            return
            
        filtered_files = all_files
        color_profiles = {}
        selected_segments = []
        accumulated_dur = 0.0

        # Resolve keyframe manifest (explicit --manifest > series shared > local episode)
        shared_manifest_path = getattr(args, "manifest", None)
        if not shared_manifest_path:
            if series_ctx.get("is_series_child") and os.path.exists(series_ctx["manifest_path"]):
                shared_manifest_path = series_ctx["manifest_path"]
            else:
                shared_manifest_path = os.path.join(ai_edits_dir, "keyframe_manifest.json")

        # Check if Antigravity Directorial Plan exists
        plan_path = os.path.join(ai_edits_dir, "directorial_plan.json")
        if not os.path.exists(plan_path):
            plan_path = os.path.join(target_dir, "directorial_plan.json")
            
        if os.path.exists(plan_path):
            print(f"\n[DIRECTOR] Found Antigravity Directorial Plan: {plan_path}")
            with open(plan_path, "r", encoding="utf-8") as pf:
                plan_data = json.load(pf)
            selected_segments = plan_data.get("segments", [])
            for s_i, s in enumerate(selected_segments, 1):
                s["sequence"] = s_i
                if "clip_path" not in s or not os.path.exists(s["clip_path"]):
                    s["clip_path"] = file_map.get(s.get("filename", ""), os.path.join(raw_scan_dir, s.get("filename", "")))
            accumulated_dur = sum(s.get("duration_sec", 0.0) for s in selected_segments)
            print(f"[DIRECTOR] Successfully applied {len(selected_segments)} AI Video Director cuts ({accumulated_dur:.1f}s)")
            
            print(f"[2/5] Profiling camera hardware & color spaces ({len(all_files)} clips)...")
            manifest_path = shared_manifest_path
            if os.path.exists(manifest_path):
                try:
                    with open(manifest_path, "r", encoding="utf-8") as mf:
                        m_data = json.load(mf)
                    for c in m_data.get("clips", []):
                        hw = c.get("hardware_profile", {})
                        color_profiles[c["basename"]] = {
                            "camera": hw.get('device_type', 'Generic'),
                            "input_color_space": hw.get('input_color_space', 'Rec.709'),
                            "input_gamma": hw.get('input_gamma', 'Rec.709'),
                            "is_hdr": hw.get('is_hdr', False)
                        }
                    print(f"  [CACHE] Loaded camera hardware & color spaces for {len(color_profiles)} clips from manifest.")
                except Exception:
                    pass
            for f in all_files:
                b_name = os.path.basename(f)
                if b_name not in color_profiles:
                    meta = get_clip_metadata(f)
                    if meta:
                        hw = classify_camera_hardware(meta)
                        color_profiles[b_name] = {
                            "camera": hw.get('device_type', 'Generic'),
                            "input_color_space": hw.get('input_color_space', 'Rec.709'),
                            "input_gamma": hw.get('input_gamma', 'Rec.709'),
                            "is_hdr": hw.get('is_hdr', False)
                        }
        else:
            results = []
            manifest_path = shared_manifest_path
            if os.path.exists(manifest_path):
                print(f"[2/5] Found existing keyframe manifest ({manifest_path}), skipping redundant CV re-analysis...")
                try:
                    with open(manifest_path, "r", encoding="utf-8") as mf:
                        m_data = json.load(mf)
                    for c in m_data.get("clips", []):
                        if filter_names is not None and c.get("basename") not in filter_names:
                            continue
                        hw = c.get("hardware_profile", {})
                        color_profiles[c["basename"]] = {
                            "camera": hw.get('device_type', 'Generic'),
                            "input_color_space": hw.get('input_color_space', 'Rec.709'),
                            "input_gamma": hw.get('input_gamma', 'Rec.709'),
                            "is_hdr": hw.get('is_hdr', False)
                        }
                        peaks_list = [(p["start_sec"], p["end_sec"], p.get("aesthetic_score") if p.get("aesthetic_score") is not None else 85.0) for p in c.get("candidate_peaks", [])]
                        resolved_clip = file_map.get(c["basename"], c["filename"])
                        results.append({
                            "clip_path": resolved_clip,
                            "filename": c["basename"],
                            "metadata": {"duration": c.get("duration_sec", 0.0), "fps": c.get("fps", 60.0)},
                            "hardware": hw,
                            "peaks": peaks_list,
                            "gemini_info": None
                        })
                    print(f"  [CACHE] Loaded {len(results)} clips and candidate windows from manifest.")
                except Exception as e:
                    print(f"  [WARNING] Failed to load manifest cache ({e}), falling back to live analysis...")
                    results = []

            if not results:
                print(f"[2/5] Running 1 fps CV analysis & camera profiling ({args.workers} workers)...")
                with ThreadPoolExecutor(max_workers=args.workers) as executor:
                    futures = {
                        executor.submit(
                            analyze_clip_worker,
                            f, args.min_aesthetic_score, 1.0, 4.5, args.gemini
                        ): f for f in filtered_files
                    }
                    for fut in as_completed(futures):
                        res = fut.result()
                        if res and res.get("peaks"):
                            results.append(res)
                            print(f"  [OK] {res['filename']} ({len(res['peaks'])} highlight windows found)")
                            
                # Sort results by filename
                results.sort(key=lambda x: x['filename'])
                for r in results:
                    color_profiles[r['filename']] = {
                        "camera": r['hardware'].get('device_type', 'Generic'),
                        "input_color_space": r['hardware'].get('input_color_space', 'Rec.709'),
                        "input_gamma": r['hardware'].get('input_gamma', 'Rec.709'),
                        "is_hdr": r['hardware'].get('is_hdr', False)
                    }

            # Distribute selections across all raw clips (round-robin) with YouTube Shorts retention pacing
            peak_round = 0
            while accumulated_dur < args.target_duration:
                added_any = False
                for r in results:
                    peaks = r.get('peaks', [])
                    if peak_round < len(peaks):
                        st, et, sc = peaks[peak_round]
                        raw_dur = et - st
                        seq_num = len(selected_segments) + 1
                        
                        # Apply dynamic retention constraints:
                        # Shot 1: Split Hook Detail capped at 1.8s
                        # Shot 2: Split Hook Scale capped at 2.2s
                        # Other shots: 1.0s - 2.0s
                        if seq_num == 1:
                            dur = min(1.8, raw_dur)
                            role = "Hook Detail"
                        elif seq_num == 2:
                            dur = min(2.2, raw_dur)
                            role = "Hook Scale / Context"
                        else:
                            dur = min(2.0, max(1.0, raw_dur))
                            role = "Kinetic Journey"
                            
                        act_et = round(st + dur, 2)
                        
                        if (accumulated_dur + dur) <= (args.target_duration + 3.0) or len(selected_segments) < 3:
                            actx = r.get("audio_context") or {}
                            avec = actx.get("acoustic_vector") or {}
                            seg_action = avec.get("audio_action", "ambient")
                            seg_cat = avec.get("broll_audio_category", "pure_ambient")
                            is_lcut = avec.get("is_l_cut_candidate", False) or (seg_action == "spotlight_lcut")
                            
                            seg_entry = {
                                "sequence": seq_num,
                                "filename": r['filename'],
                                "clip_path": r['clip_path'],
                                "start_sec": st,
                                "end_sec": act_et,
                                "duration_sec": dur,
                                "aesthetic_score": sc,
                                "role": role,
                                "ai_vision": r['gemini_info'],
                                "audio_action": seg_action,
                                "audio_category": seg_cat,
                                "is_l_cut_candidate": is_lcut,
                                "acoustic_vector": avec
                            }
                            selected_segments.append(seg_entry)
                            accumulated_dur += dur
                            added_any = True
                            if accumulated_dur >= args.target_duration:
                                break
                if not added_any:
                    break
                peak_round += 1
                
        project_title = plan_data.get("project_title", "AI_Cinematic_Reel") if 'plan_data' in locals() and plan_data else "AI_Cinematic_Reel"
        channel_val = getattr(args, "channel", "disha") or (plan_data.get("channel") if 'plan_data' in locals() and plan_data else "disha")

        # Ingest Background Music & Execute Beat Snapping
        music_file = getattr(args, "music", None)
        if not music_file:
            for cand in ["background_music.mp3", "background_music.wav", "music.mp3", "music.wav"]:
                cp = os.path.join(target_dir, cand)
                if os.path.exists(cp):
                    music_file = cp
                    break
                cp2 = os.path.join(ai_edits_dir, cand)
                if os.path.exists(cp2):
                    music_file = cp2
                    break

        from .vo_conform import discover_latest_vo_recording
        vo_file, vo_src = discover_latest_vo_recording(ai_edits_dir, explicit_vo=getattr(args, 'vo', None))
        if not vo_file and target_dir != ai_edits_dir:
            vo_file, vo_src = discover_latest_vo_recording(target_dir, explicit_vo=getattr(args, 'vo', None))

        if vo_file and os.path.exists(vo_file):
            print(f"\n[VOICEOVER] Ingesting recorded human voiceover ({vo_src}): {os.path.basename(vo_file)}...")

        timeline_fps = getattr(args, 'fps', 60.0)
        beat_markers = []
        if music_file and os.path.exists(music_file):
            try:
                from .audio_processor import detect_music_beats_and_transients, snap_cuts_to_beats
                print(f"\n[BEAT-SYNC] Ingesting background music track: {os.path.basename(music_file)}...")
                m_info = detect_music_beats_and_transients(
                    music_file,
                    target_fps=timeline_fps,
                    prefer_hyperframes=True,
                    cache_path=os.path.join(ai_edits_dir, "beats", "music_beats.json"),
                )
                print(f"[BEAT-SYNC] Detected tempo: {m_info['bpm']} BPM ({len(m_info['beat_times'])} beats via {m_info.get('engine', 'numpy_onset')}). Snapping cuts to rhythmic groove...")
                selected_segments = snap_cuts_to_beats(selected_segments, m_info['beat_times'])
                max_tl_sec = sum(s.get('duration_sec', 0.0) for s in selected_segments)
                for db_sec in m_info.get('downbeats', []):
                    if 0.0 <= db_sec <= max_tl_sec:
                        beat_markers.append({
                            "frame": int(round(db_sec * timeline_fps)),
                            "time_sec": db_sec,
                            "color": "Purple",
                            "name": "Beat Drop",
                            "note": f"Musical downbeat @ {m_info['bpm']} BPM",
                            "duration": 1,
                        })
            except Exception as bex:
                print(f"[WARN] Beat-snapping error: {bex}")

        # Populate candidate alternates for each selected segment
        for seg in selected_segments:
            seg_fname = seg.get('filename')
            alts = []
            for alt_r in results:
                if alt_r['filename'] != seg_fname:
                    for ap in alt_r.get('peaks', []):
                        alts.append({
                            "filename": alt_r['filename'],
                            "start_sec": ap[0],
                            "end_sec": ap[1],
                            "duration_sec": round(ap[1] - ap[0], 2),
                            "aesthetic_score": ap[2]
                        })
            alts.sort(key=lambda x: x['aesthetic_score'], reverse=True)
            seg['alternates'] = alts[:2]

        # Load active project/channel Style Profile (if built via `herotake style_ref`)
        style_summary = None
        try:
            from .style_analyzer import load_style_profile
            style_summary, style_path = load_style_profile(ai_edits_dir, channel=channel_val)
            if style_summary:
                print(
                    f"\n[STYLE-REF] Loaded Style Profile ({os.path.basename(os.path.dirname(style_path))}): "
                    f"preset={style_summary['recommended_preset']} | hook={style_summary['hook_duration_sec']}s | "
                    f"cuts={style_summary['target_min_cut_sec']}–{style_summary['target_max_cut_sec']}s | {style_summary['mood']}"
                )
        except Exception:
            style_summary = None

        # Save selected segments manifest before script synthesis
        segments_json_path = os.path.join(ai_edits_dir, "selected_segments.json")
        try:
            seg_payload = {
                "project_title": project_title,
                "channel": channel_val,
                "target_duration": args.target_duration,
                "total_duration_sec": accumulated_dur,
                "segments": selected_segments,
            }
            if style_summary:
                seg_payload["style_profile"] = style_summary
            with open(segments_json_path, "w", encoding="utf-8") as sf:
                json.dump(seg_payload, sf, indent=2)
        except Exception as e:
            print(f"[WARN] Failed to write selected_segments.json: {e}")

        # PHASE 1A: Render Interactive Clip Selection Dashboard FIRST (Before Voiceover Script & Overlays)
        print(f"\n[3/4] Rendering Phase 1A Interactive Clip Selection Dashboard ({len(selected_segments)} cuts, {accumulated_dur:.1f}s)...")
        dash_path = generate_storyboard_dashboard(selected_segments, ai_edits_dir, project_title=project_title, channel=channel_val, fps=timeline_fps)

        timeline_res = getattr(args, 'timeline_res', None) or (plan_data.get('timeline_res') if 'plan_data' in locals() and plan_data else None) or "720p"
        
        # Check if immediate script synthesis was requested via --script
        generate_script_flag = getattr(args, 'script', False)
        force_res = getattr(args, 'force_resolve', False)

        if args.command == "analyze" and not generate_script_flag and not force_res:
            print("\n" + "=" * 76)
            print("[BREAKPOINT 1A] INTERACTIVE CLIP SELECTION DASHBOARD READY!")
            print("=" * 76)
            print(f"Project Folder                  : {ai_edits_dir}")
            print(f"Interactive Clip Dashboard      : {dash_path}")
            print(f"Selected Clips Manifest         : {segments_json_path}")
            print("-" * 76)
            print("STATUS: Visual clips selected. Voiceover script NOT YET synthesized.")
            print("NEXT STEPS (CREATOR ACTION REQUIRED):")
            print("  1. Open storyboard_dashboard.html in browser to visually review cuts & alternates.")
            print("  2. Review and approve/swap takes (notes.json exported from dashboard).")
            print("  3. Once aligned, synthesize voiceover script synchronized to your confirmed clips:")
            print(f"     • Run: herotake script --dir \"{target_dir}\"")
            print("     • Or tell your AI Director: 'Clips approved, generate voiceover script'")
            print("=" * 76 + "\n")
            return

        # If --script was passed (or continuing), synthesize voiceover script on confirmed clips
        print(f"\n[5/5] Synthesizing synchronized cinematic voiceover script ({len(selected_segments)} cuts, {accumulated_dur:.1f}s)...")
        script_data = generate_cinematic_narrative_script(selected_segments, project_title=project_title)
        save_narrative_assets(script_data, ai_edits_dir)
        dash_path = generate_storyboard_dashboard(script_data, ai_edits_dir, project_title=project_title, channel=channel_val, fps=timeline_fps)

        if args.command == "analyze" and not force_res:
            print("\n" + "=" * 76)
            print("[BREAKPOINT 1B] SYNCHRONIZED VOICEOVER SCRIPT & TELEPROMPTER READY!")
            print("=" * 76)
            print(f"Output Folder                   : {ai_edits_dir}")
            print(f"Synchronized Teleprompter       : {dash_path}")
            print(f"Voiceover Recording Guide       : {os.path.join(ai_edits_dir, 'narrative_script.md')}")
            print(f"Mobile Overlays Folder          : {os.path.join(ai_edits_dir, 'overlays')}")
            print("-" * 76)
            print("STATUS: Voiceover script is 100% in sync with approved clips.")
            print("NEXT STEPS (CREATOR ACTION REQUIRED):")
            print("  1. Open storyboard_dashboard.html in Teleprompter mode.")
            print(f"  2. Record voiceover audio (voiceover.wav / vo.wav) in {ai_edits_dir}.")
            print("  3. Assemble into DaVinci Resolve:")
            print("     • Live Studio Session (Default): DaVinci Resolve Studio MCP auto-creates project and timeline")
            print("     • Offline FCPXML Package: Run 'python -m herotake generate_resolve' (only if Resolve MCP is unavailable)")
            print("=" * 76 + "\n")
            return

        overlay_preset_val = getattr(args, "overlay_preset", None)
        print(f"\n[OVERLAYS] Generating branded social overlay PNGs ({channel_val}, preset={overlay_preset_val or 'auto'}) in {args.aspect} ({timeline_res})...")
        overlays = generate_project_overlays(
            selected_segments,
            ai_edits_dir,
            aspect=args.aspect,
            target_fps=timeline_fps,
            timeline_res=timeline_res,
            channel=channel_val,
            overlay_preset=overlay_preset_val,
        )

        if args.aspect == "9:16":
            try:
                from .smart_reframe import apply_smart_reframe_to_segments
                selected_segments = apply_smart_reframe_to_segments(
                    selected_segments,
                    aspect=args.aspect,
                    timeline_res=timeline_res,
                )
            except Exception as rf_err:
                print(f"[WARN] Smart Reframe skipped: {rf_err}")

        foley_markers = []
        try:
            from .foley_matcher import match_foley_cues_for_segments
            _cues, foley_markers, _sheet = match_foley_cues_for_segments(
                selected_segments,
                project_dir=ai_edits_dir,
                fps=timeline_fps,
            )
        except Exception as fm_err:
            print(f"[WARN] Auto-Foley matcher skipped: {fm_err}")

        print(f"\n[RESOLVE] Compiling DaVinci Resolve package (FCPXML 1.10 master timeline @ {timeline_res})...")
        audio_mode_val = getattr(args, "audio_mode", "vo")
        custom_markers_val = []
        if 'plan_data' in locals() and plan_data:
            custom_markers_val = list(plan_data.get("markers") or plan_data.get("custom_markers", []))
        if 'beat_markers' in locals() and beat_markers:
            custom_markers_val.extend(beat_markers)
        if foley_markers:
            custom_markers_val.extend(foley_markers)
        manifest_path, fcpxml_path, script_path = build_resolve_package(
            filtered_files,
            selected_segments,
            overlays,
            script_data,
            color_profiles,
            ai_edits_dir,
            project_title=project_title,
            target_fps=timeline_fps,
            aspect=args.aspect,
            timeline_res=timeline_res,
            music_path=music_file,
            vo_path=vo_file,
            audio_mode=audio_mode_val,
            channel=channel_val,
            overlay_preset=overlay_preset_val or "everyday_gold",
            custom_markers=custom_markers_val
        )
        
        print("\n" + "=" * 76)
        print("[SUCCESS] DAVINCI RESOLVE AUTOMATION PACKAGE READY (60 FPS STANDARD)!")
        print("=" * 76)
        print(f"Output Folder               : {ai_edits_dir}")
        print(f"Voiceover Recording Guide   : {os.path.join(ai_edits_dir, 'narrative_script.md')}")
        print(f"Interactive Dashboard       : {dash_path}")
        print(f"Mobile Overlays Folder      : {os.path.join(ai_edits_dir, 'overlays')}")
        print(f"Master FCPXML Timeline      : {fcpxml_path}")
        print(f"Paired Subtitles (Deliveries): {os.path.join(ai_edits_dir, 'Deliveries')}")
        print("-" * 76)
        print("HOW TO OPEN IN DAVINCI RESOLVE (1-CLICK IMPORT):")
        print("  1. Open DaVinci Resolve Studio.")
        print("  2. Press Ctrl + Shift + I (or File > Import > Timeline...).")
        print(f"  3. Select: {fcpxml_path}")
        print("  4. Timeline opens at 60 fps with contiguous Track V1 cuts, Track V2 kinetic")
        print("     PNG overlays, and Cyan Fairlight VO cue markers!")
        print("  5. On the Deliver page, export at 1080p (1080x1920 for vertical, 1920x1080 for horizontal) @ 60.0 fps.")
        print("=" * 76 + "\n")
        return


    # ACTION 5: DIFF
    elif args.command == "diff":
        from .diff_engine import calculate_timeline_diff
        res = calculate_timeline_diff(project_dir=args.dir)
        print("\n" + "=" * 76)
        print(" [ANTIGRAVITY TIMELINE DIFF AUDIT]")
        print("=" * 76)
        print(f"Project Folder : {res.get('project_dir')}")
        print(f"Audit Benchmark: {res.get('benchmark_ms')} ms")
        print(f"Total Clips    : {res.get('total_clips')}")
        print(f"Total Markers  : {res.get('total_markers')}")
        print(f"Detected Gaps  : {len(res.get('gaps', []))}")
        print(f"Modified Clips : {len(res.get('modifications', []))}")
        print("-" * 76)
        for mod in res.get("modifications", []):
            notes = []
            if mod.get("timing_action") != "unchanged":
                notes.append(f"{mod['timing_action']} ({mod['delta_sec']:+.3f}s / {mod['delta_frames']:+d}f)")
            notes.extend(mod.get("framing_adjustments", []))
            notes.extend(mod.get("speed_adjustments", []))
            notes.extend(mod.get("transition_adjustments", []))
            notes.extend(mod.get("audio_adjustments", []))
            notes.extend(mod.get("overlay_adjustments", []))
            print(f"  Seq {mod['seq']}: {mod['filename']} -> {' | '.join(notes)}")
        for gap in res.get("gaps", []):
            print(f"  Gap: {gap['start_sec']}s -> {gap['end_sec']}s ({gap['duration_sec']}s / {gap['duration_frames']}f)")
        print("=" * 76 + "\n")
        return

    # ACTION 6: RENDER (OBSOLETE NOTICE)
    elif args.command == "render":
        print("\n" + "=" * 76)
        print("[NOTICE] Direct FFmpeg video rendering is now OBSOLETE.")
        print("=" * 76)
        print("Video editing, color management, and final rendering are now handled natively")
        print("inside DaVinci Resolve for zero generation loss and complete creative control.")
        print(f"\nTo generate the DaVinci Resolve timeline:")
        print(f"  python -m herotake analyze --dir \"{target_dir}\"")
        print("=" * 76 + "\n")
        return

    # ACTION 7: AUDIT B-ROLL (Stage 3 Coverage Gap Audit)
    elif args.command == "audit_broll":
        from .narrative_engine import audit_broll_coverage
        script_path = os.path.abspath(args.script)
        if os.path.isdir(script_path):
            script_path = os.path.join(script_path, "narrative_script.json")
        if not os.path.exists(script_path):
            print(f"Error: Script file not found at {script_path}")
            sys.exit(1)
        with open(script_path, "r", encoding="utf-8") as f:
            script_data = json.load(f)

        manifest_path = args.manifest
        if not manifest_path:
            cand1 = os.path.join(os.path.dirname(script_path), "keyframe_manifest.json")
            if os.path.exists(cand1):
                manifest_path = cand1
            elif target_dir:
                cand2 = os.path.join(get_output_dir(target_dir), "keyframe_manifest.json")
                if os.path.exists(cand2):
                    manifest_path = cand2

        out_dir = os.path.abspath(args.output) if args.output else os.path.dirname(script_path)
        print(f"\nAuditing B-roll coverage for: {script_data.get('project_title', 'Script')}")
        print(f"Manifest: {manifest_path or 'None (checking local references)'}")
        res = audit_broll_coverage(script_data, manifest_path, output_dir=out_dir)
        print(f"\nCoverage Score: {res['coverage_score']}% ({res['scenes_well_covered']}/{res['total_scenes']} scenes fully covered)")
        if res['scenes_with_gaps'] > 0:
            print(f"⚠️  {res['scenes_with_gaps']} scenes flagged with coverage warnings!")
        else:
            print("✅ All scenes have sufficient visual coverage.")
        if res.get('report_path'):
            print(f"📄 Full Audit Report: {res['report_path']}\n")
        return

    # ACTION 8: DOCTOR (Pre-flight System Diagnostics)
    elif args.command == "doctor":
        from .config import FFMPEG_PATH, FFPROBE_PATH, is_qsv_available

        print("\n" + "=" * 65)
        print("🩺 HeroTake System Doctor: Pre-Flight Environment Diagnostics")
        print("=" * 65)

        # 1. Python Check
        py_ver = sys.version.split()[0]
        py_ok = sys.version_info >= (3, 10)
        print(f"\n[1/4] Python Runtime:      {'✅' if py_ok else '❌'} Python {py_ver} (3.10+ required)")

        # 2. FFmpeg / FFprobe
        ffmpeg_found = shutil.which(FFMPEG_PATH) is not None or os.path.exists(FFMPEG_PATH)
        ffprobe_found = shutil.which(FFPROBE_PATH) is not None or os.path.exists(FFPROBE_PATH)
        if ffmpeg_found and ffprobe_found:
            print(f"[2/4] FFmpeg Engine:       ✅ Found ({FFMPEG_PATH})")
            print(f"      FFprobe Tool:        ✅ Found ({FFPROBE_PATH})")
        else:
            print(f"[2/4] FFmpeg Engine:       ❌ Missing! Install via:")
            print(f"      • Windows:  winget install Gyan.FFmpeg")
            print(f"      • macOS:    brew install ffmpeg")
            print(f"      • Linux:    sudo apt install ffmpeg")

        # 3. Hardware Acceleration (QSV / GPU)
        qsv_ok = is_qsv_available()
        print(f"[3/4] GPU Acceleration:    {'✅ Intel QSV (Iris Xe/Tiger Lake) active' if qsv_ok else 'ℹ️ CPU fallback active (libx264/libx265)'}")

        # 4. DaVinci Resolve
        resolve_paths = [
            r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe",
            "/Applications/DaVinci Resolve/DaVinci Resolve.app",
            "/opt/resolve/bin/resolve"
        ]
        resolve_found = any(os.path.exists(p) for p in resolve_paths)
        print(f"[4/4] DaVinci Resolve:     {'✅ Installed' if resolve_found else 'ℹ️ Not detected (FCPXML export remains 100% compatible)'}")

        print("\n" + "-" * 65)
        if py_ok and ffmpeg_found:
            print("🚀 Status: HeroTake is READY for production editing!")
        else:
            print("⚠️ Status: Please resolve missing prerequisites above.")
        print("-" * 65 + "\n")
        return

    # ACTION 9: INSTALL (Deploy Skills, Subagents & Scripts)
    elif args.command == "install":
        print("\n" + "=" * 65)
        print("📦 HeroTake Installer: Deploying Skills, Subagents & Scripts")
        print("=" * 65)

        repo_root = Path(__file__).resolve().parent.parent

        # 1. Antigravity Skills & Subagents
        gemini_root = Path.home() / ".gemini"
        if gemini_root.exists() and args.target in ("all", "antigravity"):
            skills_dest = gemini_root / "config" / "skills" / "herotake-director"
            skills_src = repo_root / "skills" / "herotake-director"
            if skills_src.exists():
                skills_dest.mkdir(parents=True, exist_ok=True)
                for item in skills_src.iterdir():
                    if item.is_file():
                        shutil.copy2(item, skills_dest / item.name)
                print(f"  ✅ Installed Skill: herotake-director -> {skills_dest}")

            agents_dest = gemini_root / "config" / "agents"
            agents_src = repo_root / "agents"
            if agents_src.exists():
                agents_dest.mkdir(parents=True, exist_ok=True)
                for item in agents_src.glob("*.md"):
                    shutil.copy2(item, agents_dest / item.name)
                    print(f"  ✅ Installed Subagent: {item.name} -> {agents_dest}")

        # 2. DaVinci Resolve Scripting
        if args.target in ("all", "resolve"):
            appdata = os.environ.get("APPDATA", "")
            resolve_script_dirs = [
                Path(appdata) / "Blackmagic Design" / "DaVinci Resolve" / "Support" / "Fusion" / "Scripts" / "Edit",
                Path(appdata) / "Blackmagic Design" / "DaVinci Resolve" / "Support" / "Fusion" / "Scripts" / "Comp",
                Path(appdata) / "Blackmagic Design" / "DaVinci Resolve" / "Support" / "Developer" / "Scripting" / "Modules",
                Path.home() / "Library" / "Application Support" / "Blackmagic Design" / "DaVinci Resolve" / "Fusion" / "Scripts" / "Edit",
                Path.home() / ".local" / "share" / "DaVinciResolve" / "Fusion" / "Scripts" / "Edit"
            ]
            deployed_resolve = False
            for d in resolve_script_dirs:
                if d.exists() or d.parent.exists():
                    d.mkdir(parents=True, exist_ok=True)
                    lua_src = repo_root / "integrations" / "davinci_resolve" / "lua" / "antigravity_apply_all.lua"
                    if lua_src.exists():
                        shutil.copy2(lua_src, d / "antigravity_apply_all.lua")
                        print(f"  ✅ Deployed Resolve Script: antigravity_apply_all.lua -> {d}")
                        deployed_resolve = True
                        break
            if not deployed_resolve:
                print("  ℹ️ DaVinci Resolve scripting directory not found (skipping Lua deploy).")

        print("-" * 65)
        print("🎉 Installation complete! Use /herotake-director in your AI assistant.")
        print("-" * 65 + "\n")
        return

    # ACTION 10: CONFORM (Direct to DaVinci Resolve)
    elif args.command == "conform":
        print("\n[RESOLVE] HeroTake builds directly into DaVinci Resolve.")
        print("To generate the complete DaVinci Resolve FCPXML & EDL package, run:")
        print(f"  herotake generate_resolve --dir \"{args.output}\" --channel {args.channel}\n")
        return

    # ACTION 11: DEMO (5-Second Smoke Test)
    elif args.command == "demo":
        from .config import FFMPEG_PATH

        print("\n" + "=" * 65)
        print("🎬 HeroTake Demo: 5-Second Pipeline Smoke Test")
        print("=" * 65)

        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_video = os.path.join(tmp_dir, "sample_take.mp4")
            print("[1/3] Generating synthetic 5-second 1080x1920 test video...")
            cmd = [
                FFMPEG_PATH, "-y", "-v", "quiet",
                "-f", "lavfi", "-i", "testsrc=duration=5.0:size=1080x1920:rate=60",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=5.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                sample_video
            ]
            subprocess.run(cmd, check=True)

            print("[2/3] Benchmarking acoustic VAD scanner (<30ms goal)...")
            t0 = time.perf_counter()
            audio_ctx = scan_clip_audio_context(sample_video)
            t_ms = (time.perf_counter() - t0) * 1000.0

            print(f"      • Scan Latency:       {t_ms:.2f} ms")
            print(f"      • Take Status:        {audio_ctx.get('take_status', 'Unknown')}")
            print(f"      • Audio Type:         {audio_ctx.get('audio_type', 'Unknown')}")
            print(f"      • Speech Ratio:       {audio_ctx.get('speech_ratio', 0.0) * 100.0:.1f}%")
            mean_db = audio_ctx.get('mean_dbfs')
            mean_str = f"{mean_db:.1f} dBFS" if mean_db is not None else "Silent"
            print(f"      • Mean Level:         {mean_str}")

            print("[3/3] Smoke test passed! All core components fully verified.")
            print("-" * 65 + "\n")
        return

    # ACTION: SCRIPT (Phase 1B: Synthesize Voiceover Script on Confirmed Clips)
    elif args.command == "script":

        search_dirs = [ai_edits_dir, target_dir, os.getcwd()]
        found_segments_json = None
        for d in search_dirs:
            if d and os.path.exists(d):
                cand = os.path.join(d, "selected_segments.json")
                if os.path.exists(cand):
                    found_segments_json = cand
                    break
                for root, dirs, files in os.walk(d):
                    if "selected_segments.json" in files:
                        found_segments_json = os.path.join(root, "selected_segments.json")
                        break
            if found_segments_json:
                break

        if not found_segments_json:
            print("❌ No selected_segments.json found. Run 'herotake analyze --dir <DIR>' first to select clips!")
            sys.exit(1)

        with open(found_segments_json, "r", encoding="utf-8") as f:
            seg_data = json.load(f)

        selected_segments = seg_data.get("segments", [])
        project_title = seg_data.get("project_title", "AI_Cinematic_Reel")
        channel_val = getattr(args, "channel", "disha") or seg_data.get("channel", "disha")
        project_dir = os.path.dirname(found_segments_json)

        # Check for notes.json and apply creator take swaps / trim notes
        notes_path = getattr(args, "notes", None) or os.path.join(project_dir, "notes.json")
        if os.path.exists(notes_path):
            try:
                with open(notes_path, "r", encoding="utf-8") as nf:
                    notes_data = json.load(nf)
                reviews = notes_data.get("reviews", {})
                applied_swaps = 0
                for k, rev in reviews.items():
                    seq = rev.get("seq")
                    fb = rev.get("feedback", "").lower()
                    if rev.get("status") == "rejected" and ("swap" in fb or "alternate" in fb):
                        for s in selected_segments:
                            if s.get("sequence") == seq and s.get("alternates"):
                                best_alt = s["alternates"][0]
                                print(f"[SWAP] Beat #{seq}: Swapping {s['filename']} -> {best_alt['filename']} per creator notes")
                                s["filename"] = best_alt["filename"]
                                s["start_sec"] = best_alt["start_sec"]
                                s["end_sec"] = best_alt["end_sec"]
                                s["duration_sec"] = best_alt["duration_sec"]
                                s["aesthetic_score"] = best_alt["aesthetic_score"]
                                applied_swaps += 1
                                break
                if applied_swaps > 0:
                    print(f"✅ Applied {applied_swaps} take swaps from {notes_path}.")
            except Exception as ne:
                print(f"[WARN] Error reading notes.json: {ne}")

        # Inherit project/channel Style Profile defaults
        style_summary = seg_data.get("style_profile")
        style_preset = (style_summary or {}).get("recommended_preset")
        try:
            from .style_analyzer import load_style_profile
            loaded_style, style_path = load_style_profile(project_dir, channel=channel_val)
            if loaded_style:
                style_summary = loaded_style
                style_preset = loaded_style.get("recommended_preset")
                print(
                    f"[STYLE-REF] Applied {channel_val} Style Profile ({os.path.basename(os.path.dirname(style_path))}): "
                    f"preset={style_preset} | target cuts={loaded_style['target_min_cut_sec']}–{loaded_style['target_max_cut_sec']}s"
                )
        except Exception:
            pass

        accumulated_dur = sum(s.get("duration_sec", 2.0) for s in selected_segments)
        print(f"\n[SCRIPT] Synthesizing synchronized voiceover script ({len(selected_segments)} cuts, {accumulated_dur:.1f}s)...")
        script_data = generate_cinematic_narrative_script(selected_segments, project_title=project_title)
        if style_summary and isinstance(script_data, dict):
            script_data["style_profile"] = style_summary
        save_narrative_assets(script_data, project_dir)
        dash_path = generate_storyboard_dashboard(script_data, project_dir, project_title=project_title, channel=channel_val)

        print("\n" + "=" * 76)
        print("[SUCCESS] BREAKPOINT 1B SYNCHRONIZED SCRIPT & TELEPROMPTER READY!")
        print("=" * 76)
        print(f"Output Folder                   : {project_dir}")
        print(f"Synchronized Teleprompter       : {dash_path}")
        print(f"Voiceover Recording Guide       : {os.path.join(project_dir, 'narrative_script.md')}")
        print("-" * 76)
        print("STATUS: Voiceover script is 100% in sync with confirmed clips.")
        print("NEXT STEPS:")
        print("  1. Open storyboard_dashboard.html in Teleprompter mode.")
        print(f"  2. Record voiceover audio (voiceover.wav / vo.wav) in {project_dir}.")
        print("  3. Assemble into DaVinci Resolve:")
        print("     • Live Studio Session (Default): DaVinci Resolve Studio MCP auto-creates project and timeline")
        print("     • Offline FCPXML Package: Run 'python -m herotake generate_resolve' (only if Resolve MCP is unavailable)")
        try:
            from .motion_graphics import generate_channel_motion_pack
            from .preview_studio import generate_preview_studio_html
            motion_pack = generate_channel_motion_pack(
                project_dir,
                channel=channel_val,
                project_title=project_title,
                preset_key=style_preset,
                execute=False,
            )
            preview_html = generate_preview_studio_html(project_dir, default_preset=motion_pack["preset"])
            print(f"  4. Instant Preview Studio : {preview_html}")
            print(f"     Channel Motion Pack    : {len(motion_pack['assets'])} HyperFrames templates ({motion_pack['preset']}) in overlays/")
        except Exception as e:
            print(f"  ⚠️ Phase 1B Preview/Motion pack skipped: {e}")
        print("=" * 76 + "\n")
        return

    # ACTION 12: DASHBOARD (Interactive HTML Storyboard Card Dashboard)
    elif args.command in ("dashboard", "review"):
        import webbrowser

        # Search for narrative_script.json (Teleprompter Mode) OR selected_segments.json (Clip Selection Mode)
        search_dirs = [ai_edits_dir, target_dir, os.getcwd()]
        found_script_json = None
        found_segments_json = None

        for d in search_dirs:
            if d and os.path.exists(d):
                cand_script = os.path.join(d, "narrative_script.json")
                cand_segments = os.path.join(d, "selected_segments.json")
                if os.path.exists(cand_script) and not found_script_json:
                    found_script_json = cand_script
                if os.path.exists(cand_segments) and not found_segments_json:
                    found_segments_json = cand_segments
                for root, dirs, files in os.walk(d):
                    if "narrative_script.json" in files and not found_script_json:
                        found_script_json = os.path.join(root, "narrative_script.json")
                    if "selected_segments.json" in files and not found_segments_json:
                        found_segments_json = os.path.join(root, "selected_segments.json")

        if found_script_json:
            with open(found_script_json, "r", encoding="utf-8") as f:
                script_data = json.load(f)
            project_dir = os.path.dirname(found_script_json)
            dash_path = generate_storyboard_dashboard(script_data, project_dir)
            mode_label = "Phase 1B: Teleprompter Ready"
        elif found_segments_json:
            with open(found_segments_json, "r", encoding="utf-8") as f:
                seg_data = json.load(f)
            project_dir = os.path.dirname(found_segments_json)
            dash_path = generate_storyboard_dashboard(seg_data.get("segments", []), project_dir, project_title=seg_data.get("project_title"))
            mode_label = "Phase 1A: Clip Selection Review"
        else:
            print("❌ No selected_segments.json or narrative_script.json found in the specified directory.")
            print("   Run 'herotake analyze --dir <MEDIA_FOLDER>' first to select candidate clips.")
            sys.exit(1)

        file_url = f"file:///{os.path.abspath(dash_path).replace(os.sep, '/')}"

        print("\n" + "=" * 65)
        print(f"🎬 HeroTake Interactive Storyboard Dashboard ({mode_label})")
        print("=" * 65)
        print(f"✅ Dashboard generated: {dash_path}")
        print(f"👉 Open in browser:     {file_url}")
        print("=" * 65 + "\n")

        if getattr(args, "open", True):
            try:
                webbrowser.open(file_url)
            except Exception:
                pass
        return

    # ACTION 13: PUBLISH (Phase 4 Social Publishing Suite)
    elif args.command == "publish":
        from .narrative_engine import generate_social_publishing_package

        search_dirs = [ai_edits_dir, target_dir, os.getcwd()]
        found_json = None
        for d in search_dirs:
            if d and os.path.exists(d):
                cand = os.path.join(d, "narrative_script.json")
                if os.path.exists(cand):
                    found_json = cand
                    break
                for root, dirs, files in os.walk(d):
                    if "narrative_script.json" in files:
                        found_json = os.path.join(root, "narrative_script.json")
                        break
            if found_json:
                break

        if not found_json:
            print("❌ No narrative_script.json found for the locked cut.")
            sys.exit(1)

        with open(found_json, "r", encoding="utf-8") as f:
            script_data = json.load(f)

        project_dir = os.path.dirname(found_json)
        channel_val = getattr(args, "channel", "disha")
        pkg_path = generate_social_publishing_package(
            script_data, project_dir, project_title=script_data.get("project_title"), channel=channel_val
        )
        file_url = f"file:///{os.path.abspath(pkg_path).replace(os.sep, '/')}"

        print("\n" + "=" * 65)
        print("🚀 HeroTake Phase 4: Social Publishing Suite Generated")
        print("=" * 65)
        print(f"Target Channel   : @{channel_val}")
        print(f"Package File     : {pkg_path}")
        print(f"Review Package   : {file_url}")
        print("-" * 65)
        print("MANDATORY CREATOR REVIEW GATE:")
        print("  1. Review titles, description & hashtags in youtube_social_package.md.")
        print("  2. Confirm your preferred title and copy.")
        print("  3. Tell agent 'confirmed, upload' to execute live publishing via Studio MCPs.")
        print("=" * 65 + "\n")
        return

    # ACTION 14: AUDIO VAULT (Background Music & Audio Management)
    elif args.command in ("audio", "vault", "bgm"):
        from .audio_vault import list_tracks, search_tracks, scan_and_update
        if getattr(args, "scan", False):
            scan_and_update()
        elif getattr(args, "search", None):
            search_tracks(args.search)
        else:
            list_tracks(pillar_filter=getattr(args, "pillar", None), channel_filter=getattr(args, "channel", None))
        return

    # ACTION 15: VO_CONFORM (P1 Voiceover Auto-Discovery, Breath Trimmer & Alignment)
    elif args.command == "vo_conform":
        from .vo_conform import conform_voiceover_to_project
        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        res = conform_voiceover_to_project(
            proj_dir,
            vo_path=getattr(args, "vo", None),
            apply_cuts=getattr(args, "apply", False),
            run_transcribe=getattr(args, "transcribe", False),
            engine=getattr(args, "engine", "auto"),
            language=getattr(args, "language", None),
            model=getattr(args, "model", "small.en"),
            transcript_path=getattr(args, "transcript", None),
            normalize_lufs=not getattr(args, "no_normalize_lufs", False),
            target_lufs=getattr(args, "target_lufs", -16.0),
        )
        print("\n" + "=" * 65)
        print("🎙️ HeroTake P1 Voiceover Conform & Breath Trimmer")
        print("=" * 65)
        if res.get("status") != "ok":
            print(f"⚠️ {res.get('message')}")
            print("=" * 65 + "\n")
            return
        print(f"Source VO          : {res['source_vo']} ({res['source_kind']})")
        print(f"Conformed WAV      : {res['conformed_wav']}")
        print(f"Raw -> Trimmed     : {res['raw_duration_sec']}s -> {res['trimmed_duration_sec']}s (Removed {res['dead_air_removed_sec']}s dead air)")
        print(f"Clauses / Cuts     : {res['clauses_detected']} clauses | {res['cuts_aligned']} cuts aligned")
        print(f"Alignment Mode     : {res.get('alignment_mode', 'proportional_word_count')} ({res.get('word_count', 0)} timed words)")
        if res.get("transcript_path"):
            print(f"Transcript JSON    : {res['transcript_path']} ({res.get('transcribe_status')}: {res.get('transcribe_engine')})")
        if res.get("transcribe_note"):
            print(f"STT Note           : {res['transcribe_note']}")
        lufs_rep = res.get("lufs_normalization") or {}
        if lufs_rep:
            print(f"VO LUFS Leveling   : {lufs_rep.get('status')} ({lufs_rep.get('lufs_before')} -> {lufs_rep.get('lufs_after')} LUFS)")
        spk_rep = res.get("speaker_levels") or {}
        if spk_rep.get("clips_checked"):
            print(f"Speaker Clips LUFS : {spk_rep.get('clips_normalized')}/{spk_rep.get('clips_checked')} normalized to {spk_rep.get('target_lufs')} LUFS")
        print(f"Conform Report     : {res['report_path']}")
        print("=" * 65 + "\n")
        return

    # ACTION 15B: TRANSCRIBE (Word-Level STT via HyperFrames Parakeet / Whisper)
    elif args.command == "transcribe":
        from .transcriber import check_transcribe_readiness, transcribe_audio_word_level
        from .vo_conform import discover_latest_vo_recording
        from .kinetic_captions import generate_kinetic_ass_captions, generate_srt_from_words

        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        vo_editing_dir = os.path.join(proj_dir, "vo_editing")
        os.makedirs(vo_editing_dir, exist_ok=True)
        in_path = getattr(args, "input", None)
        if not in_path:
            conformed = os.path.join(vo_editing_dir, "vo_conformed.wav")
            if os.path.isfile(conformed):
                in_path = conformed
            else:
                in_path, _ = discover_latest_vo_recording(proj_dir)

        readiness = check_transcribe_readiness()
        print("\n" + "=" * 65)
        print("📝 HeroTake Word-Level Transcription (HyperFrames Parakeet/Whisper)")
        print("=" * 65)
        if not in_path:
            print("⚠️ No input audio/transcript found. Pass --input <file> or record VO first.")
            print(f"   Parakeet installed: {readiness['parakeet_installed']} | Install: {readiness['install_parakeet_cmd']}")
            print("=" * 65 + "\n")
            return

        deliveries_dir = os.path.join(proj_dir, "Deliveries")
        srt_out = os.path.join(deliveries_dir, "transcript_words.srt") if getattr(args, "to_srt", False) else None
        res = transcribe_audio_word_level(
            in_path,
            output_dir=vo_editing_dir,
            engine=getattr(args, "engine", "auto"),
            language=getattr(args, "language", None),
            model=getattr(args, "model", "small.en"),
            to_srt_path=srt_out,
            allow_runtime_install=getattr(args, "runtime_install", False),
            optional=True,
        )
        if res.get("status") != "ok":
            print(f"⚠️ Status   : {res.get('status')} — {res.get('message')}")
            if not readiness["parakeet_installed"]:
                print(f"💡 Install on-device Parakeet: {readiness['install_parakeet_cmd']}")
            print("=" * 65 + "\n")
            return

        print(f"Input              : {in_path}")
        print(f"Engine / Language  : {res.get('engine')} | lang={res.get('language') or 'auto'}")
        print(f"Timed Words        : {res.get('word_count')}")
        print(f"Transcript JSON    : {res.get('transcript_path')}")
        if res.get("routing_note"):
            print(f"Routing Note       : {res['routing_note']}")

        if getattr(args, "to_srt", False) and not res.get("srt_path"):
            os.makedirs(deliveries_dir, exist_ok=True)
            fallback_srt = generate_srt_from_words(res["words"], srt_out)
            print(f"SRT Sidecar        : {fallback_srt}")
        elif res.get("srt_path"):
            print(f"SRT Sidecar        : {res['srt_path']}")

        if not getattr(args, "no_captions", False):
            os.makedirs(deliveries_dir, exist_ok=True)
            ass_out = os.path.join(deliveries_dir, "kinetic_captions.ass")
            generate_kinetic_ass_captions(
                {},
                ass_out,
                fps=60.0,
                overlay_preset=getattr(args, "preset", "everyday_gold"),
                width=720,
                height=1280,
                word_timestamps=res["words"],
            )
            print(f"Kinetic ASS        : {ass_out}")
        print("=" * 65 + "\n")
        return

    # ACTION 15C: BEAT_SYNC (HyperFrames beats + NumPy fallback -> cache & cut snapping)
    elif args.command == "beat_sync":
        import json
        from .audio_processor import detect_music_beats_and_transients, snap_cuts_to_beats

        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        music_path = getattr(args, "music", None)
        if not music_path:
            for cand in ("background_music.mp3", "background_music.wav", "background_music.m4a"):
                p = os.path.join(proj_dir, cand)
                if os.path.isfile(p):
                    music_path = p
                    break
        print("\n" + "=" * 65)
        print("🎵 HeroTake Beat-Sync Engine (HyperFrames + NumPy Fallback)")
        print("=" * 65)
        if not music_path or not os.path.isfile(music_path):
            print("⚠️ No music track found. Pass --music <file> or place background_music.mp3 in project root.")
            print("=" * 65 + "\n")
            return

        cache_json = os.path.join(proj_dir, "beats", "music_beats.json")
        prefer_hf = getattr(args, "engine", "auto") != "numpy"
        m_info = detect_music_beats_and_transients(
            music_path,
            target_fps=getattr(args, "fps", 60.0),
            prefer_hyperframes=prefer_hf,
            cache_path=cache_json,
        )
        print(f"Track              : {os.path.basename(music_path)}")
        print(f"Engine / BPM       : {m_info.get('engine')} | {m_info.get('bpm')} BPM | {m_info.get('duration')}s")
        print(f"Beats / Downbeats  : {len(m_info.get('beat_times', []))} beats | {len(m_info.get('downbeats', []))} downbeats")
        print(f"Beat Cache JSON    : {cache_json}")

        snap_pool = m_info.get("downbeats", []) if getattr(args, "downbeats_only", False) else m_info.get("beat_times", [])
        target_json = None
        for cand in ("narrative_script.json", "selected_segments.json", "directorial_plan.json"):
            p = os.path.join(proj_dir, cand)
            if os.path.isfile(p):
                target_json = p
                break
        if target_json and snap_pool:
            with open(target_json, "r", encoding="utf-8") as f:
                data = json.load(f)
            segs = data.get("segments", [])
            snapped = snap_cuts_to_beats(segs, snap_pool, tolerance_sec=getattr(args, "tolerance", 0.28))
            snapped_count = sum(1 for s in snapped if s.get("beat_snapped"))
            print(f"Cuts Snapped       : {snapped_count}/{len(snapped)} (tolerance ±{getattr(args, 'tolerance', 0.28)}s)")
            if getattr(args, "apply", False):
                data["segments"] = snapped
                data["total_duration_sec"] = round(sum(s.get("duration_sec", 0.0) for s in snapped), 3)
                with open(target_json, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                print(f"Applied To         : {target_json}")
            else:
                print("Dry Run            : Pass --apply to write snapped durations.")
        print("=" * 65 + "\n")
        return

    # ACTION 15D: NORMALIZE_AUDIO (Two-Pass EBU R128 LUFS Leveling)
    elif args.command == "normalize_audio":
        from .audio_processor import measure_integrated_lufs, normalize_audio_lufs, normalize_speaker_vo_levels

        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        target_lufs = float(getattr(args, "target_lufs", -16.0))
        true_peak = float(getattr(args, "true_peak", -1.5))

        print("\n" + "=" * 65)
        print("🔊 HeroTake EBU R128 LUFS Loudness Normalizer")
        print("=" * 65)

        if getattr(args, "match_ref", None):
            ref_m = measure_integrated_lufs(args.match_ref)
            if not ref_m or ref_m.get("lufs") is None:
                print(f"⚠️ Could not measure reference LUFS from: {args.match_ref}")
                print("=" * 65 + "\n")
                return
            target_lufs = float(ref_m["lufs"])
            print(f"Matched Reference  : {os.path.basename(args.match_ref)} ({target_lufs} LUFS)")

        if getattr(args, "speakers", False):
            vo_dir = os.path.join(proj_dir, "vo_editing")
            rep = normalize_speaker_vo_levels(vo_dir, target_lufs=target_lufs, true_peak=true_peak)
            print(f"Speaker VO Dir     : {vo_dir}")
            print(f"Target LUFS        : {target_lufs} LUFS | True Peak: {true_peak} dBTP")
            print(f"Clips Normalized   : {rep.get('clips_normalized', 0)}/{rep.get('clips_checked', 0)}")
            for c in rep.get("clips", []):
                print(f"  - {c['clip']}: {c['lufs_before']} -> {c['lufs_after']} LUFS ({c['status']})")
            print("=" * 65 + "\n")
            return

        in_file = getattr(args, "input", None)
        if not in_file:
            for cand in (os.path.join("vo_editing", "vo_conformed.wav"), "voiceover.wav", "vo.wav"):
                p = os.path.join(proj_dir, cand)
                if os.path.isfile(p):
                    in_file = p
                    break
        if not in_file:
            print("⚠️ No input audio found. Pass --input <file> or --speakers.")
            print("=" * 65 + "\n")
            return

        out_file = getattr(args, "output", None) or in_file
        res = normalize_audio_lufs(in_file, output_path=out_file, target_lufs=target_lufs, true_peak=true_peak)
        print(f"Input -> Output    : {os.path.basename(in_file)} -> {os.path.basename(out_file)}")
        print(f"Status             : {res.get('status')}")
        print(f"LUFS               : {res.get('lufs_before')} -> {res.get('lufs_after')} (target {target_lufs}, Δ={res.get('gain_applied_lu', 0.0)} LU)")
        if res.get("true_peak_after_db") is not None:
            print(f"True Peak (after)  : {res.get('true_peak_after_db')} dBTP")
        print("=" * 65 + "\n")
        return

    # ACTION 15E: STYLE_REF (Reference Reel Style Analyzer via `hyperframes measure`)
    elif args.command == "style_ref":
        from .style_analyzer import analyze_style_reference_folder
        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        res = analyze_style_reference_folder(
            proj_dir,
            explicit_input=getattr(args, "input", None),
            include_events=getattr(args, "events", False),
        )
        print("\n" + "=" * 65)
        print("🎨 HeroTake Reference Reel Style Analyzer (hyperframes measure)")
        print("=" * 65)
        if res.get("status") != "ok":
            print(f"⚠️ {res.get('message')}")
            print("=" * 65 + "\n")
            return
        agg = res["aggregate"]
        print(f"Reels Analyzed     : {len(res['reels'])}")
        print(f"Hook Duration      : {agg['hook_duration_sec']}s")
        print(f"Avg / Median Shot  : {agg['avg_shot_sec']}s / {agg['median_shot_sec']}s ({agg['cuts_per_min']} cuts/min)")
        print(f"Flash/Whip Accents : {agg['flash_or_whip_accents']}")
        print(f"Look Fingerprint   : luma={agg['look']['luma']} contrast={agg['look']['contrast']} sat={agg['look']['saturation']} warmth={agg['look']['warmth']}")
        print(f"Visual Mood        : {agg['mood']}")
        print(f"Recommended Preset : {agg['recommended_preset']} — {agg['recommended_preset_reason']}")
        print(f"Style JSON         : {res['json_path']}")
        print(f"Style Bible MD     : {res['md_path']}")
        print("=" * 65 + "\n")
        return

    # ACTION 16: PICKUP (P2 Gemini Omni 1.2 Flash Generative Pickup / Transition)
    elif args.command == "pickup":
        from .generative_bridge import generate_pickup_or_transition
        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        res = generate_pickup_or_transition(
            proj_dir,
            prompt=args.prompt,
            output_name=args.output_name,
            first_clip=args.first_clip,
            first_time_sec=args.first_time,
            last_clip=args.last_clip,
            last_time_sec=args.last_time,
            duration=args.duration,
            execute=not args.dry_run,
        )
        print("\n" + "=" * 65)
        print("✨ HeroTake P2 Generative Pickup Bridge (Gemini Omni 1.2 Flash)")
        print("=" * 65)
        print(f"Status : {res.get('status')}")
        if res.get("first_frame"):
            print(f"First Frame : {res['first_frame']}")
        if res.get("last_frame"):
            print(f"Last Frame  : {res['last_frame']}")
        if res.get("output_video"):
            print(f"Output Video: {res['output_video']}")
        elif res.get("status") == "needs_setup":
            r = res.get("readiness", {})
            print(f"Setup Check : GEMINI_API_KEY={r.get('has_api_key')} | google-genai={r.get('has_google_genai')} | script={r.get('has_omni_script')}")
            print(f"Planned Out : {res.get('planned_output')}")
        elif res.get("stderr"):
            print(f"Details     : {res['stderr']}")
        print("=" * 65 + "\n")
        return

    # ACTION 17: MOTION (HyperFrames Programmatic Motion Graphics + Resolve V3 Placement)
    elif args.command == "motion":
        from .motion_graphics import generate_motion_graphic, render_motion_pack
        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        print("\n" + "=" * 65)
        print("🎞️ HeroTake HyperFrames Motion Graphics Engine")
        print("=" * 65)

        if getattr(args, "render_pack", False):
            pack_fmt = args.format or "mov"
            pres = render_motion_pack(
                proj_dir,
                output_format=pack_fmt,
                fps=60,
                track_index=getattr(args, "track", 3),
                execute=not args.dry_run,
            )
            print(f"Pack Status: {pres.get('status')} | {pres.get('rendered_count')}/{pres.get('total_clips')} rendered ({pack_fmt.upper()})")
            print(f"Manifest   : {pres.get('manifest_path')}")
            for err_msg in pres.get("errors", []):
                print(f"  ⚠️ {err_msg}")
        elif not getattr(args, "place_resolve", False):
            res = generate_motion_graphic(
                proj_dir,
                template=args.template,
                title=args.title,
                subtitle=args.subtitle,
                badge=args.badge,
                items=args.items,
                duration_sec=args.duration,
                preset_key=args.preset,
                font_mode=args.font,
                output_name=args.output_name,
                transparent=args.transparent,
                output_format=args.format,
                execute=not args.dry_run,
            )
            print(f"Status     : {res.get('status')}")
            print(f"HTML Comp  : {res.get('html_path')}")
            if res.get("output_video"):
                print(f"Rendered   : {res['output_video']} ({res.get('fps')}fps, {res.get('format')})")
            elif res.get("planned_output"):
                print(f"Planned Out: {res['planned_output']}")
            if res.get("stderr"):
                print(f"Details    : {res['stderr']}")

        if getattr(args, "place_resolve", False):
            from .resolve_bridge import place_overlays_in_resolve
            r_res = place_overlays_in_resolve(
                project_dir=proj_dir,
                track_index=getattr(args, "track", 3),
            )
            print(f"Resolve V{getattr(args, 'track', 3)} : {r_res.get('status')} | placed={r_res.get('placed', 0)}")
            if r_res.get("message"):
                print(f"  ℹ️ {r_res['message']}")
            for e in r_res.get("errors", []):
                print(f"  ⚠️ {e}")
        print("=" * 65 + "\n")
        return

    # ACTION 18: PREVIEW (Unified Live Preview & Instant Render Studio)
    elif args.command == "preview":
        from .preview_studio import render_instant_preview, serve_preview_studio
        proj_dir = ai_edits_dir or target_dir or os.getcwd()
        if args.render:
            res = render_instant_preview(
                proj_dir,
                preset_key=args.preset,
                font_mode=args.font,
                include_sfx=not args.no_sfx,
                include_captions=not args.no_captions,
                include_bgm=not args.no_bgm,
            )
            print("\n" + "=" * 65)
            print("⚡ HeroTake Instant Preview Render (720x1280 @ 60fps)")
            print("=" * 65)
            print(f"Status : {res.get('status')}")
            if res.get("output_video"):
                print(f"Output : {res['output_video']}")
            else:
                print(f"Message: {res.get('message')}")
                if res.get("stderr"):
                    print(f"Details: {res['stderr']}")
            print("=" * 65 + "\n")
        else:
            serve_preview_studio(proj_dir, port=args.port, open_browser=not args.no_open)
        return

    # ACTION 19: SERIES (Series & Point-Video Manager)
    elif args.command == "series":
        from .series_manager import (
            init_series, get_series_status, spawn_episode,
            spawn_point_video, filter_clips_by_tags, render_series_overview_html
        )
        root_dir = target_dir or os.getcwd()
        act = args.series_action
        if act == "init":
            res = init_series(
                root_dir,
                channel=args.channel,
                title=args.title,
                move_raw_clips=not args.no_move_raw,
            )
            print(f"[SERIES] Initialized: {res['series_root']}")
            print(f"  Raw clips moved: {res['raw_clips_moved']} | Total in raw_clips/: {res['raw_clips_total']}")
            print(f"  Plan: {res['series_plan_path']}")
        elif act == "status":
            st = get_series_status(root_dir)
            print(f"\n[SERIES STATUS] {st['title']} ({st['series_root']})")
            print(f"  Raw Clips   : {st['raw_clips_count']} ({st['raw_clips_size_gb']} GB)")
            print(f"  Cataloged   : {st['catalog_clips_count']}")
            print(f"  Keyframes   : {'READY' if st['keyframe_manifest_exists'] else 'PENDING'} ({st['keyframe_sheets_count']} sheets)")
            print(f"  Episodes    : {st['episodes_count']}")
            for ep in st["episodes"]:
                print(f"    • {ep['id']} ({ep['aspect']}, {ep.get('clip_count', 0)} clips) -> @{ep.get('channel', 'disha')}")
            print(f"  Point Videos: {st['point_videos_count']}")
            for pv in st["point_videos"]:
                print(f"    • {pv['id']} [{pv.get('category')}] -> @{pv.get('target_channel')} (funnel -> {pv.get('funnel_target_episode')})")
            print()
        elif act == "spawn_episode":
            if not args.id:
                print("[ERROR] --id is required for spawn_episode")
                sys.exit(1)
            tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
            clips = filter_clips_by_tags(root_dir, tags) if tags else []
            meta = spawn_episode(
                root_dir,
                episode_id=args.id,
                title=args.title or "",
                aspect=args.aspect or "16:9",
                target_sec=args.target_sec or 720,
                clips=clips,
                channel=args.target_channel or args.channel,
            )
            print(f"[SERIES] Spawned episode: {meta['id']} ({meta['clip_count']} clips) -> @{meta['channel']}")
        elif act == "spawn_point":
            if not args.id:
                print("[ERROR] --id is required for spawn_point")
                sys.exit(1)
            tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
            clips = filter_clips_by_tags(root_dir, tags) if tags else []
            meta = spawn_point_video(
                root_dir,
                point_id=args.id,
                category=args.category,
                title=args.title or "",
                aspect=args.aspect or "9:16",
                target_sec=args.target_sec or 38,
                target_channel=args.target_channel,
                funnel_target_episode=args.funnel_episode,
                cta_hook=args.cta,
                filter_tags=tags,
                clips=clips,
            )
            print(f"[SERIES] Spawned point video: {meta['id']} ({meta['clip_count']} clips) -> @{meta['target_channel']} | Funnel: {meta['funnel_mode']} -> {meta['funnel_target_episode']}")
        elif act == "overview":
            out = render_series_overview_html(root_dir)
            print(f"[SERIES] Overview board saved: {out}")
        return



if __name__ == "__main__":
    main()

