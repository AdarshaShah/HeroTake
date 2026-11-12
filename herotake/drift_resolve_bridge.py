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

def query_drift_timeline():
    """
    Queries running Drift instance via MCP stdio to extract the active timeline and clips.
    """
    if not os.path.exists(DRIFT_EXE):
        return None, "Drift binary not found."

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

        if not resp2:
            return None, "Empty response from Drift MCP."

        data2 = json.loads(resp2)
        if "result" in data2 and "content" in data2["result"]:
            raw_text = data2["result"]["content"][0]["text"]
            timeline_data = json.loads(raw_text)
            return timeline_data, None
        return None, f"Unexpected response format: {resp2}"
    except Exception as e:
        return None, str(e)

def conform_drift_to_resolve(output_dir, channel="disha", music_path=None):
    """
    Extracts locked cuts from Drift and compiles the DaVinci Resolve FCPXML package.
    """
    timeline, err = query_drift_timeline()
    if err or not timeline:
        return False, f"Could not read Drift timeline: {err}"

    tracks = timeline.get("tracks", [])
    v_track = next((t for t in tracks if t.get("type") == "video"), None)
    if not v_track or not v_track.get("items"):
        return False, "Drift timeline has no video clips placed."

    clips_data = v_track.get("items", [])
    footage_files = []
    segments = []

    for idx, c in enumerate(clips_data, 1):
        src_path = c.get("path") or c.get("asset_path")
        if not src_path or not os.path.exists(src_path):
            continue
        if src_path not in footage_files:
            footage_files.append(src_path)

        in_sec = float(c.get("trim_in", c.get("src_in", 0.0)))
        out_sec = float(c.get("trim_out", c.get("src_out", in_sec + c.get("dur", 3.0))))
        dur_sec = float(c.get("dur", out_sec - in_sec))

        segments.append({
            "sequence": idx,
            "filename": os.path.basename(src_path),
            "clip_path": os.path.abspath(src_path),
            "start_sec": in_sec,
            "end_sec": out_sec,
            "duration_sec": dur_sec,
            "role": f"Cut {idx:02d}",
            "visual_description": f"Locked cut from Drift: {os.path.basename(src_path)}"
        })

    if not segments:
        return False, "No valid clip segments parsed from Drift."

    if build_resolve_package:
        m_path, fcpxml_path, s_path = build_resolve_package(
            footage_files=footage_files,
            segments=segments,
            output_dir=output_dir,
            target_fps=float(timeline.get("fps", 60.0)),
            music_path=music_path,
            channel=channel
        )
        return True, {
            "fcpxml": fcpxml_path,
            "markers": m_path,
            "total_cuts": len(segments),
            "duration_sec": timeline.get("dur", 0.0)
        }
    else:
        return True, {"segments": segments, "total_cuts": len(segments)}

if __name__ == "__main__":
    tl, err = query_drift_timeline()
    if err:
        print(f"Error querying Drift: {err}")
    else:
        print(f"Drift Timeline Status: Name='{tl.get('name')}', Clips={tl.get('clips')}, Duration={tl.get('dur')}s, FPS={tl.get('fps')}")
