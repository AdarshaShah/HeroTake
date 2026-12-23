#!/usr/bin/env python3
"""
Antigravity DaVinci Resolve Studio MCP Server
---------------------------------------------
Model Context Protocol (stdio JSON-RPC) server connecting Antigravity AI
directly to a live DaVinci Resolve Studio instance via the native
DaVinciResolveScript Python API (no Free-version IPC/Alt+A workaround).
"""

import json
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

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
    """Connects directly to the running DaVinci Resolve Studio process."""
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
        return (
            None,
            "DaVinci Resolve Studio instance not reachable. Ensure DaVinci Resolve Studio is open "
            "and Preferences > System > General > External scripting using is set to 'Local'.",
        )
    return resolve, None


def _get_active_context():
    resolve, err = _connect_resolve_studio()
    if err:
        return None, None, None, err
    pm = resolve.GetProjectManager()
    proj = pm.GetCurrentProject() if pm else None
    if not proj:
        return resolve, pm, None, "No project is currently open in DaVinci Resolve Studio."
    tl = proj.GetCurrentTimeline()
    return resolve, pm, tl, None


def _hex_to_rgb01(hex_color):
    h = str(hex_color or "#FFFFFF").lstrip("#")
    if len(h) != 6:
        return [1.0, 1.0, 1.0]
    return [round(int(h[i : i + 2], 16) / 255.0, 4) for i in (0, 2, 4)]


def _resolve_overlay_preset_args(args):
    preset_key = str(args.get("preset", "everyday_gold")).strip().lower()
    try:
        from herotake.overlay_engine import OVERLAY_SELECTOR_PRESETS

        cfg = OVERLAY_SELECTOR_PRESETS.get(preset_key, OVERLAY_SELECTOR_PRESETS["everyday_gold"])
    except Exception:
        cfg = {
            "name": "Everyday Gold",
            "line1_color": "#FFFFFF",
            "line2_color": "#F9D807",
            "halo_color": "#FFFFFF",
            "halo_softness": 17.0,
            "halo_glow": 0.65,
            "shadow_softness": 12.0,
            "shadow_opacity": 0.88,
            "line_spacing": 0.80,
        }
    return {
        "preset": preset_key,
        "preset_name": cfg.get("name", preset_key),
        "track_index": int(args.get("track_index", 2)),
        "line1_rgb": _hex_to_rgb01(cfg.get("line1_color", "#FFFFFF")),
        "line2_rgb": _hex_to_rgb01(cfg.get("line2_color", "#F9D807")),
        "halo_rgb": _hex_to_rgb01(cfg.get("halo_color", "#FFFFFF")),
        "halo_softness": float(cfg.get("halo_softness", 17.0)),
        "halo_glow": float(cfg.get("halo_glow", 0.65)),
        "shadow_softness": float(cfg.get("shadow_softness", 12.0)),
        "shadow_opacity": float(cfg.get("shadow_opacity", 0.88)),
        "line_spacing": float(cfg.get("line_spacing", 0.80)),
    }


def _apply_iris_xe_studio_preset(proj, tl, aspect="9:16"):
    """Enforces 720x1280 @ 60fps and Smart Render Cache (Laptop_IrisXe_FastVertical_60fps)."""
    is_vert = aspect != "16:9"
    w = "720" if is_vert else "1280"
    h = "1280" if is_vert else "720"
    for target in (proj, tl):
        if not target:
            continue
        try:
            target.SetSetting("timelineResolutionWidth", w)
            target.SetSetting("timelineResolutionHeight", h)
            target.SetSetting("timelineFrameRate", "60")
        except Exception:
            pass
    try:
        proj.SetSetting("perfRenderCacheMode", "smart")
    except Exception:
        pass


def _tool_get_status(_args):
    resolve, _pm, tl, err = _get_active_context()
    if err:
        return {"status": "error", "message": err}
    proj = resolve.GetProjectManager().GetCurrentProject()
    info = {
        "status": "ok",
        "edition": "DaVinci Resolve Studio",
        "project": proj.GetName(),
        "render_cache_mode": proj.GetSetting("perfRenderCacheMode"),
        "timeline": None,
    }
    if tl:
        start_f = tl.GetStartFrame()
        end_f = tl.GetEndFrame()
        info["timeline"] = {
            "name": tl.GetName(),
            "start_frame": start_f,
            "end_frame": end_f,
            "frame_count": max(0, (end_f or 0) - (start_f or 0)),
            "width": tl.GetSetting("timelineResolutionWidth"),
            "height": tl.GetSetting("timelineResolutionHeight"),
            "fps": tl.GetSetting("timelineFrameRate"),
            "video_tracks": tl.GetTrackCount("video"),
            "audio_tracks": tl.GetTrackCount("audio"),
        }
    return info


def _tool_add_marker(args):
    _resolve, _pm, tl, err = _get_active_context()
    if err:
        return {"status": "error", "message": err}
    if not tl:
        return {"status": "error", "message": "No active timeline open in DaVinci Resolve Studio."}
    frame = int(args["frame"])
    color = args.get("color", "Cyan")
    name = args.get("name", "Marker")
    note = args.get("note", "")
    duration = int(args.get("duration", 1))
    ok = tl.AddMarker(frame, color, name, note, duration)
    return {
        "status": "ok" if ok else "error",
        "frame": frame,
        "color": color,
        "name": name,
        "added": bool(ok),
    }


def _tool_sync_markers(args):
    _resolve, _pm, tl, err = _get_active_context()
    if err:
        return {"status": "error", "message": err}
    if not tl:
        return {"status": "error", "message": "No active timeline open in DaVinci Resolve Studio."}
    project_dir = args.get("project_dir")
    if not project_dir:
        return {"status": "error", "message": "Provide project_dir containing resolve_manifest.json."}
    manifest_path = os.path.join(os.path.abspath(project_dir), "resolve_manifest.json")
    if not os.path.isfile(manifest_path):
        return {"status": "error", "message": f"Manifest not found: {manifest_path}"}
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    timelines = manifest.get("timelines", [])
    markers = timelines[0].get("markers", []) if timelines else []
    added = 0
    for m in markers:
        if tl.AddMarker(
            int(m.get("frame", 0)),
            m.get("color", "Cyan"),
            m.get("name", "Marker"),
            m.get("note", ""),
            int(m.get("duration", 1)),
        ):
            added += 1
    return {"status": "ok", "injected": added, "total": len(markers)}


def _tool_import_timeline(args):
    resolve, pm, _tl, err = _get_active_context()
    if err and "No project is currently open" not in err:
        return {"status": "error", "message": err}
    fcpxml_path = os.path.abspath(args["path"])
    if not os.path.isfile(fcpxml_path):
        return {"status": "error", "message": f"FCPXML not found: {fcpxml_path}"}

    proj = pm.GetCurrentProject()
    if not proj and args.get("project_name"):
        proj = pm.CreateProject(args["project_name"]) or pm.LoadProject(args["project_name"])
    if not proj:
        return {"status": "error", "message": "No active project in DaVinci Resolve Studio."}

    mp = proj.GetMediaPool()
    tl_name = args.get("timeline_name") or os.path.splitext(os.path.basename(fcpxml_path))[0]
    opts = {
        "timelineName": tl_name,
        "importSourceClips": True,
    }
    if args.get("source_clips_path"):
        opts["sourceClipsPath"] = args["source_clips_path"]

    new_tl = mp.ImportTimelineFromFile(fcpxml_path, opts)
    if not new_tl:
        return {"status": "error", "message": f"Resolve Studio could not import {fcpxml_path}"}

    proj.SetCurrentTimeline(new_tl)
    aspect = args.get("aspect", "9:16")
    _apply_iris_xe_studio_preset(proj, new_tl, aspect=aspect)
    return {
        "status": "ok",
        "project": proj.GetName(),
        "timeline": new_tl.GetName(),
        "resolution": "720x1280" if aspect != "16:9" else "1280x720",
        "fps": 60,
        "render_cache": "smart",
    }


def _tool_export_feedback(args):
    resolve, _pm, tl, err = _get_active_context()
    if err:
        return {"status": "error", "message": err}
    if not tl:
        return {"status": "error", "message": "No active timeline open in DaVinci Resolve Studio."}

    project_dir = os.path.abspath(args.get("project_dir") or os.getcwd())
    os.makedirs(project_dir, exist_ok=True)
    edl_path = os.path.join(project_dir, "timeline_feedback.edl")
    fcpxml_path = os.path.join(project_dir, "timeline_feedback.fcpxml")
    tl.Export(edl_path, resolve.EXPORT_EDL, resolve.EXPORT_NONE)
    tl.Export(fcpxml_path, resolve.EXPORT_FCPXML_1_10, resolve.EXPORT_NONE)

    try:
        from herotake.diff_engine import calculate_timeline_diff

        return calculate_timeline_diff(project_dir=project_dir)
    except Exception as exc:
        return {"status": "exported", "edl": edl_path, "fcpxml": fcpxml_path, "diff_error": str(exc)}


def _tool_apply_overlay_preset(args):
    _resolve, _pm, tl, err = _get_active_context()
    if err:
        return {"status": "error", "message": err}
    if not tl:
        return {"status": "error", "message": "No active timeline open in DaVinci Resolve Studio."}

    cfg = _resolve_overlay_preset_args(args)
    track_idx = cfg["track_index"]
    items = tl.GetItemListInTrack("video", track_idx) or []
    styled = 0
    l1 = cfg["line1_rgb"]
    halo = cfg["halo_rgb"]

    for item in items:
        comp_count = item.GetFusionCompCount() or 0
        if comp_count <= 0:
            continue
        comp = item.GetFusionCompByIndex(1)
        if not comp:
            continue
        tools = comp.GetToolList(False, "TextPlus") or {}
        tool_iter = tools.values() if isinstance(tools, dict) else tools
        for tp in tool_iter:
            try:
                tp.LineSpacing = cfg["line_spacing"]
                tp.Red1, tp.Green1, tp.Blue1 = l1[0], l1[1], l1[2]
                tp.Enabled2 = 1
                tp.Red2, tp.Green2, tp.Blue2 = halo[0], halo[1], halo[2]
                tp.Softness2 = cfg["halo_softness"]
                tp.Opacity2 = cfg["halo_glow"]
                tp.Enabled3 = 1
                tp.Red3, tp.Green3, tp.Blue3 = 0.0, 0.0, 0.0
                tp.Softness3 = cfg["shadow_softness"]
                tp.Opacity3 = cfg["shadow_opacity"]
                styled += 1
            except Exception:
                pass

    return {
        "status": "ok",
        "preset": cfg["preset_name"],
        "track_index": track_idx,
        "styled_text_plus_count": styled,
    }


TOOLS = [
    {
        "name": "davinci_get_status",
        "description": "Inspects active DaVinci Resolve Studio project, timeline name, frame count, resolution, and tracks.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "davinci_sync_markers",
        "description": "Injects all beat cuts, voiceover markers, downbeats, and hook flags live into the active DaVinci Resolve Studio timeline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_dir": {"type": "string", "description": "Project directory containing resolve_manifest.json"}
            },
            "required": ["project_dir"],
        },
    },
    {
        "name": "davinci_add_marker",
        "description": "Adds a color-coded marker live at a frame number in DaVinci Resolve Studio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "frame": {"type": "integer", "description": "Frame number"},
                "color": {"type": "string", "description": "Color name (Cyan, Yellow, Pink, Green, Red, Blue, Purple, Fuchsia)"},
                "name": {"type": "string", "description": "Marker label"},
                "note": {"type": "string", "description": "Optional lyric or editorial note"},
                "duration": {"type": "integer", "description": "Duration in frames (default 1)"},
            },
            "required": ["frame"],
        },
    },
    {
        "name": "davinci_import_timeline",
        "description": "Imports an FCPXML 1.10 timeline directly into DaVinci Resolve Studio and enforces 720x1280 @ 60fps + Smart Render Cache.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to project_timeline.fcpxml"},
                "timeline_name": {"type": "string", "description": "Optional timeline name"},
                "project_name": {"type": "string", "description": "Optional project name if none open"},
                "source_clips_path": {"type": "string", "description": "Optional raw_clips folder path"},
                "aspect": {"type": "string", "description": "Aspect ratio: 9:16 (default) or 16:9"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "davinci_export_feedback",
        "description": "Exports the live DaVinci Resolve Studio timeline (EDL & FCPXML) and computes timeline diff feedback.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_dir": {"type": "string", "description": "Project directory for exported feedback & diff audit"}
            },
        },
    },
    {
        "name": "davinci_apply_overlay_preset",
        "description": "Applies a HeroTake Overlay Selector Preset (Editorial Tuck + Diffuse Halo Shadow) directly to Fusion Text+ items in DaVinci Resolve Studio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preset": {
                    "type": "string",
                    "description": "Preset key: everyday_gold, arcade_cafe, road_trip, acid_cyber, quiet_luxury, chili_bistro, tokyo_cobalt, western_ghats",
                },
                "track_index": {
                    "type": "integer",
                    "description": "Video track index containing Text+ titles (default 2)",
                },
            },
            "required": ["preset"],
        },
    },
]

TOOL_HANDLERS = {
    "davinci_get_status": _tool_get_status,
    "davinci_sync_markers": _tool_sync_markers,
    "davinci_add_marker": _tool_add_marker,
    "davinci_import_timeline": _tool_import_timeline,
    "davinci_export_feedback": _tool_export_feedback,
    "davinci_apply_overlay_preset": _tool_apply_overlay_preset,
}


def handle_jsonrpc(msg):
    msg_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "davinci-resolve-studio-mcp",
                    "version": "2.0.0",
                },
            },
        }
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"tools": TOOLS},
        }
    elif method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments", {})
        handler = TOOL_HANDLERS.get(tool_name)
        if not handler:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method {tool_name} not found"},
            }
        res = handler(args)
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(res, indent=2),
                    }
                ]
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Unsupported method: {method}"},
    }


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            resp = handle_jsonrpc(msg)
            if resp:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": str(exc)},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
