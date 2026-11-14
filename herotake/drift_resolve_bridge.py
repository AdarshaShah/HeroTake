import os
import sys
import json
import glob
import shutil
import subprocess

try:
    from .resolve_generator import build_resolve_package
except ImportError:
    try:
        from herotake.resolve_generator import build_resolve_package
    except Exception:
        build_resolve_package = None

def find_drift_binary():
    """Dynamically finds the Drift executable in PATH, WindowsApps, or known install locations."""
    which_bin = shutil.which("drift") or shutil.which("drift.exe")
    if which_bin:
        return which_bin

    # Check known WindowsApps package paths directly (avoiding parent directory listing permission restrictions)
    known_winapps = [
        r"C:\Program Files\WindowsApps\CutWireStudios.CutWireDrift_0.9.1.0_x64__hns3ptt4zvfbj\drift.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WindowsApps", "drift.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "CutWireDrift", "drift.exe"),
    ]
    for p in known_winapps:
        if p and os.path.exists(p):
            return p

    # Fallback to checking running process if accessible
    try:
        cmd = ["powershell", "-NoProfile", "-Command", "(Get-Process drift -ErrorAction SilentlyContinue).Path"]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        if res.returncode == 0 and res.stdout.strip():
            proc_path = res.stdout.strip().splitlines()[0]
            if os.path.exists(proc_path):
                return proc_path
    except Exception:
        pass

    return "drift.exe"

DRIFT_EXE = find_drift_binary()

def query_drift_timeline(fallback_dir=None):
    """
    Deterministic Timeline Query:
    1. First tries querying active running Drift instance via MCP stdio.
    2. Fallback A: Checks for *.drift project bundle files in fallback_dir or current directory.
    3. Fallback B: Checks for directorial_plan.json in fallback_dir or current directory.
    Guarantees deterministic timeline access without runtime socket deadlocks!
    """
    timeline_data = None
    stdio_err = None

    # 1. Attempt live Drift MCP stdio query if executable exists
    if os.path.exists(DRIFT_EXE):
        init_msg = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "Antigravity", "version": "1.0"}}}) + "\n"
        notif_msg = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        inspect_msg = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "inspect", "arguments": {"clips": True, "detail": True}}}) + "\n"

        try:
            proc = subprocess.Popen(
                [DRIFT_EXE, "--mcp-stdio"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            proc.stdin.write(init_msg)
            proc.stdin.write(notif_msg)
            proc.stdin.write(inspect_msg)
            proc.stdin.flush()

            resp1 = proc.stdout.readline()
            resp2 = proc.stdout.readline()
            proc.kill()

            if resp2:
                data2 = json.loads(resp2)
                if "result" in data2 and "content" in data2["result"]:
                    raw_text = data2["result"]["content"][0]["text"]
                    timeline_data = json.loads(raw_text)
                    return timeline_data, None
        except Exception as e:
            stdio_err = str(e)
    else:
        stdio_err = "Drift binary not found."

    # 2. Fallback A: Check for *.drift project files
    search_dirs = [d for d in [fallback_dir, os.getcwd(), "."] if d and os.path.isdir(d)]
    for sdir in search_dirs:
        drift_files = glob.glob(os.path.join(sdir, "*.drift")) + glob.glob(os.path.join(sdir, "**", "*.drift"), recursive=True)
        if drift_files:
            try:
                with open(drift_files[0], "r", encoding="utf-8") as df:
                    d_data = json.load(df)
                    if "tracks" in d_data or "clips" in d_data:
                        return d_data, None
            except Exception:
                pass

    # 3. Fallback B: Check for directorial_plan.json
    for sdir in search_dirs:
        plan_p = os.path.join(sdir, "directorial_plan.json")
        if os.path.exists(plan_p):
            try:
                with open(plan_p, "r", encoding="utf-8") as pf:
                    p_data = json.load(pf)
                    # Convert directorial_plan.json segments into standard timeline structure
                    segs = p_data.get("segments", [])
                    if segs:
                        items = []
                        acc = 0.0
                        for s_i, s in enumerate(segs):
                            dur = float(s.get("duration_sec", 2.0))
                            st = float(s.get("start_sec", 0.0))
                            items.append({
                                "name": s.get("filename", f"Cut_{s_i+1}.mp4"),
                                "path": s.get("clip_path", s.get("filename", "")),
                                "start": acc,
                                "duration": dur,
                                "inPoint": st,
                                "outPoint": st + dur,
                                "role": s.get("role", f"Cut {s_i+1}")
                            })
                            acc += dur
                        tl_constructed = {
                            "name": p_data.get("project_title", "Directorial_Timeline"),
                            "dur": acc,
                            "fps": p_data.get("fps", 60.0),
                            "tracks": [
                                {"type": "overlay", "items": []},
                                {"type": "subtitle", "items": []},
                                {"type": "video", "items": items},
                                {"type": "audio", "items": []}
                            ]
                        }
                        return tl_constructed, None
            except Exception:
                pass

    return None, f"Could not inspect live Drift MCP ({stdio_err}) and no valid .drift or directorial_plan.json fallback found."

def find_voiceover_file(search_dirs):
    """Auto-discovers recorded human voiceover audio file (.mp3 / .wav / .m4a)."""
    vo_names = ["voiceover", "vo", "narration", "dual_voiceover", "speech"]
    for d in search_dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            for f in os.listdir(d):
                low = f.lower()
                if low.endswith(('.mp3', '.wav', '.m4a')):
                    stem = os.path.splitext(low)[0]
                    if any(v in stem for v in vo_names) and not "music" in stem and not "bgm" in stem:
                        return os.path.abspath(os.path.join(d, f))
        except Exception:
            pass
    return None

def conform_drift_to_resolve(output_dir, channel="disha", music_path=None, vo_path=None):
    """
    Extracts locked cuts from Drift and compiles the DaVinci Resolve FCPXML package
    and Remotion composition specification deterministically.
    """
    timeline, err = query_drift_timeline(fallback_dir=output_dir)
    if err or not timeline:
        return False, f"Could not read Drift timeline: {err}"

    tracks = timeline.get("tracks", [])
    
    # Locate Video Track (typically Track 2 or first video track)
    v_track = next((t for t in tracks if t.get("type") == "video"), None)
    if not v_track and len(tracks) > 2:
        v_track = tracks[2]
        
    if not v_track or not v_track.get("items"):
        return False, "Drift timeline has no video clips placed."

    # Locate Overlay Track (typically Track 0)
    overlay_track = next((t for t in tracks if t.get("type") in ("overlay", "shape")), None)
    if not overlay_track and len(tracks) > 0:
        overlay_track = tracks[0]

    # Locate Audio Tracks (Track 3 = VO, Track 4 = Music Bed in 5-track layout)
    audio_tracks = [t for t in tracks if t.get("type") == "audio"]
    drift_vo = None
    drift_music = None

    for at in audio_tracks:
        for item in at.get("items", []):
            p = item.get("path") or ""
            p_low = p.lower()
            if any(k in p_low for k in ("vo", "voiceover", "narration")) and not drift_vo:
                drift_vo = p
            elif not drift_music:
                drift_music = p

    # Auto-discover VO if not explicitly passed
    if not vo_path:
        vo_path = drift_vo or find_voiceover_file([output_dir, os.path.dirname(output_dir), os.getcwd()])

    if not music_path and drift_music:
        music_path = drift_music

    clips_data = v_track.get("items", [])
    footage_files = []
    segments = []

    for idx, c in enumerate(clips_data, 1):
        src_path = c.get("path") or c.get("asset_path")
        if not src_path:
            continue
        if src_path not in footage_files:
            footage_files.append(src_path)

        in_sec = float(c.get("inPoint", c.get("trim_in", c.get("src_in", 0.0))))
        dur_sec = float(c.get("duration", c.get("dur", 2.5)))
        out_sec = float(c.get("outPoint", in_sec + dur_sec))

        # Check B-roll Spoken Audio Alignment (Type 1 Mute, Type 2 Foley, Type 3 Candid L-Cut)
        seg_action = c.get("audio_action", "ambient")
        seg_cat = c.get("audio_category", "pure_ambient")
        is_lcut = c.get("is_l_cut_candidate", False)

        if seg_action == "ambient" and os.path.exists(src_path):
            try:
                from .audio_scanner import scan_clip_audio_context
            except ImportError:
                try:
                    from herotake.audio_scanner import scan_clip_audio_context
                except Exception:
                    scan_clip_audio_context = None
            if scan_clip_audio_context:
                try:
                    actx = scan_clip_audio_context(src_path)
                    if actx and "acoustic_vector" in actx:
                        avec = actx["acoustic_vector"]
                        seg_action = avec.get("audio_action", "ambient")
                        seg_cat = avec.get("broll_audio_category", "pure_ambient")
                        is_lcut = avec.get("is_l_cut_candidate", False)
                except Exception:
                    pass

        segments.append({
            "sequence": idx,
            "filename": os.path.basename(src_path),
            "clip_path": os.path.abspath(src_path),
            "start_sec": in_sec,
            "end_sec": out_sec,
            "duration_sec": dur_sec,
            "role": c.get("role", f"Cut {idx:02d}"),
            "visual_description": f"Locked cut from Drift: {os.path.basename(src_path)}",
            "audio_action": seg_action,
            "audio_category": seg_cat,
            "is_l_cut_candidate": is_lcut
        })

    if not segments:
        return False, "No valid clip segments parsed from Drift."

    # Parse Overlays
    parsed_overlays = []
    if overlay_track and overlay_track.get("items"):
        for o_i, o_item in enumerate(overlay_track.get("items", [])):
            o_path = o_item.get("path") or o_item.get("filepath", "")
            if o_path:
                parsed_overlays.append({
                    "sequence": o_i + 1,
                    "filepath": os.path.abspath(o_path),
                    "filename": os.path.basename(o_path),
                    "start_sec": float(o_item.get("start", 0.0)),
                    "duration_sec": float(o_item.get("duration", 2.0)),
                    "headline": o_item.get("name", f"Overlay {o_i+1}"),
                    "subline": "",
                    "tag": "DRIFT_TITLE"
                })

    # Music override if present on Drift audio track
    if not music_path and audio_track and audio_track.get("items"):
        first_audio = audio_track["items"][0]
        a_path = first_audio.get("path")
        if a_path and os.path.exists(a_path):
            music_path = a_path

    target_fps = float(timeline.get("fps", 60.0))
    proj_title = timeline.get("name", "Drift_Locked_Timeline")

    if build_resolve_package:
        m_path, fcpxml_path, edl_path = build_resolve_package(
            footage_files=footage_files,
            segments=segments,
            overlays=parsed_overlays,
            output_dir=output_dir,
            project_title=proj_title,
            target_fps=target_fps,
            music_path=music_path,
            vo_path=vo_path,
            channel=channel
        )
        remotion_path = os.path.join(output_dir, "remotion_timeline.json")
        return True, {
            "fcpxml": fcpxml_path,
            "markers": edl_path,
            "remotion": remotion_path if os.path.exists(remotion_path) else None,
            "total_cuts": len(segments),
            "total_overlays": len(parsed_overlays),
            "duration_sec": timeline.get("dur", sum(s["duration_sec"] for s in segments))
        }
    else:
        return True, {"segments": segments, "total_cuts": len(segments)}

if __name__ == "__main__":
    tl, err = query_drift_timeline()
    if err:
        print(f"Error querying Drift: {err}")
    else:
        print(f"Drift Timeline Status: Name='{tl.get('name')}', Clips={tl.get('clips')}, Duration={tl.get('dur')}s, FPS={tl.get('fps')}")
