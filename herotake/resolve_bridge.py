"""
Direct DaVinci Resolve Studio Bridge Helper (Non-MCP)
------------------------------------------------------
Lightweight helper calling Blackmagic Design's native `DaVinciResolveScript` API
for CLI-driven Track V3 motion-overlay placement (`herotake motion --place-resolve`).
NOTE: All AI/agent MCP control goes directly through DaVinci Resolve Studio 21.2+'s
built-in native `ResolveMCP.exe` server — no custom Resolve MCP wrapper is used.
"""

import json
import os
import sys

RESOLVE_SCRIPT_API = os.environ.get(
    "RESOLVE_SCRIPT_API",
    r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting",
)
RESOLVE_SCRIPT_LIB = os.environ.get(
    "RESOLVE_SCRIPT_LIB",
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll",
)
RESOLVE_MODULES_DIR = os.path.join(RESOLVE_SCRIPT_API, "Modules")


def _connect_resolve_studio():
    if os.path.isdir(RESOLVE_MODULES_DIR) and RESOLVE_MODULES_DIR not in sys.path:
        sys.path.insert(0, RESOLVE_MODULES_DIR)
    os.environ.setdefault("RESOLVE_SCRIPT_API", RESOLVE_SCRIPT_API)
    os.environ.setdefault("RESOLVE_SCRIPT_LIB", RESOLVE_SCRIPT_LIB)
    try:
        import DaVinciResolveScript as dvr  # type: ignore
    except Exception as exc:
        return None, f"Failed to import DaVinciResolveScript from {RESOLVE_MODULES_DIR}: {exc}"
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        return None, (
            "DaVinci Resolve Studio instance not reachable. Ensure Resolve Studio 21.2+ is open "
            "and Preferences > System > General > External scripting using is set to 'Local'."
        )
    return resolve, None


def _get_or_create_bin(mp, bin_name="Motion_Overlays_V3"):
    root = mp.GetRootFolder()
    for sub in (root.GetSubFolderList() or []):
        if sub.GetName() == bin_name:
            return sub
    return mp.AddSubFolder(root, bin_name) or root


def place_overlays_in_resolve(project_dir=None, track_index=3, bin_name="Motion_Overlays_V3", clips=None):
    """
    Imports rendered transparent HyperFrames motion overlays (.mov/.webm) into
    a Media Pool bin and places them video-only onto Track V3 (or requested
    `track_index`) at their exact record frames in DaVinci Resolve Studio.
    """
    resolve, err = _connect_resolve_studio()
    if err:
        return {"status": "error", "message": err}
    pm = resolve.GetProjectManager()
    proj = pm.GetCurrentProject() if pm else None
    if not proj:
        return {"status": "error", "message": "No project is currently open in DaVinci Resolve Studio."}
    tl = proj.GetCurrentTimeline()
    if not tl:
        return {"status": "error", "message": "No active timeline open in DaVinci Resolve Studio."}

    mp = proj.GetMediaPool()
    default_track = int(track_index)
    clips_spec = clips
    if not clips_spec:
        if not project_dir:
            return {"status": "error", "message": "Provide project_dir (with overlays/motion_manifest.json) or explicit clips list."}
        manifest_path = os.path.join(os.path.abspath(project_dir), "overlays", "motion_manifest.json")
        if not os.path.isfile(manifest_path):
            return {"status": "error", "message": f"Motion manifest not found: {manifest_path}"}
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
        clips_spec = manifest.get("clips", [])
        default_track = int(manifest.get("track_index", track_index))

    valid_specs = []
    skipped = []
    max_track = default_track
    for entry in clips_spec:
        cpath = entry.get("output_path") or entry.get("path")
        if not cpath or not os.path.isfile(cpath):
            skipped.append({"name": entry.get("name"), "reason": "file_missing", "path": cpath})
            continue
        t_idx = int(entry.get("track_index") or default_track)
        if t_idx > max_track:
            max_track = t_idx
        valid_specs.append({
            "name": entry.get("name") or os.path.basename(cpath),
            "path": os.path.abspath(cpath),
            "track_index": t_idx,
            "record_frame": int(entry.get("record_frame", 0)),
        })

    if not valid_specs:
        return {"status": "skipped", "message": "No rendered overlay files found to place.", "placed": 0, "skipped": skipped}

    while (tl.GetTrackCount("video") or 0) < max_track:
        if not tl.AddTrack("video"):
            break

    target_bin = _get_or_create_bin(mp, bin_name=bin_name)
    mp.SetCurrentFolder(target_bin)
    existing_by_path = {}
    for item in (target_bin.GetClipList() or []):
        try:
            fp = item.GetClipProperty("File Path")
            if fp:
                existing_by_path[os.path.normcase(os.path.abspath(fp))] = item
        except Exception:
            pass

    tl_start = int(tl.GetStartFrame() or 0)
    placed_items = []
    errors = []

    for spec in valid_specs:
        key = os.path.normcase(spec["path"])
        media_item = existing_by_path.get(key)
        if not media_item:
            imported = mp.ImportMedia([spec["path"]]) or []
            if not imported:
                errors.append(f"Import failed: {spec['path']}")
                continue
            media_item = imported[0]
            existing_by_path[key] = media_item

        clip_info = {
            "mediaPoolItem": media_item,
            "trackIndex": spec["track_index"],
            "recordFrame": tl_start + spec["record_frame"],
            "mediaType": 1,
        }
        appended = mp.AppendToTimeline([clip_info]) or []
        if appended:
            placed_items.append({
                "name": spec["name"],
                "track_index": spec["track_index"],
                "record_frame": tl_start + spec["record_frame"],
                "path": spec["path"],
            })
        else:
            errors.append(f"AppendToTimeline failed for {spec['name']} on V{spec['track_index']}")

    return {
        "status": "ok" if placed_items else "error",
        "timeline": tl.GetName(),
        "video_tracks": tl.GetTrackCount("video"),
        "bin": bin_name,
        "placed": len(placed_items),
        "placed_items": placed_items,
        "skipped": skipped,
        "errors": errors,
    }
