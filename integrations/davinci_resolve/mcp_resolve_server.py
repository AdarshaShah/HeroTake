#!/usr/bin/env python3
"""
Antigravity DaVinci Resolve MCP Server
-------------------------------------
Standard Model Context Protocol (stdio JSON-RPC) server connecting Antigravity AI
directly to DaVinci Resolve (Free & Studio) via the non-blocking IPC Bridge.
"""

import sys
import os
import json
import time

IPC_DIR = r"c:\Users\91947\Videos\.agents\bridge_ipc"
REQ_FILE = os.path.join(IPC_DIR, "request.lua")
RESP_FILE = os.path.join(IPC_DIR, "response.json")

def to_lua_val(val):
    if val is None:
        return "nil"
    elif isinstance(val, bool):
        return "true" if val else "false"
    elif isinstance(val, (int, float)):
        return str(val)
    elif isinstance(val, str):
        esc = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{esc}"'
    elif isinstance(val, list):
        items = [to_lua_val(x) for x in val]
        return "{" + ", ".join(items) + "}"
    elif isinstance(val, dict):
        items = [f'["{k}"] = {to_lua_val(v)}' for k, v in val.items()]
        return "{" + ", ".join(items) + "}"
    return f'"{str(val)}"'

def send_resolve_command(action, params=None, timeout_sec=2.5):
    os.makedirs(IPC_DIR, exist_ok=True)
    if os.path.exists(RESP_FILE):
        try: os.remove(RESP_FILE)
        except Exception: pass

    req_data = {
        "action": action,
        "params": params or {},
        "timestamp": time.time()
    }
    
    lua_code = f"return {to_lua_val(req_data)}\n"
    with open(REQ_FILE, "w", encoding="utf-8") as f:
        f.write(lua_code)

    # Poll for response
    start_t = time.time()
    while time.time() - start_t < timeout_sec:
        if os.path.exists(RESP_FILE):
            try:
                with open(RESP_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read().strip()
                if content:
                    os.remove(RESP_FILE)
                    return json.loads(content)
            except Exception:
                pass
        time.sleep(0.1)

    # If response not yet returned, check if request was at least picked up
    picked_up = not os.path.exists(REQ_FILE)
    return {
        "status": "queued" if not picked_up else "in_progress",
        "message": "Command dispatched to DaVinci Resolve queue. Press Alt+A in Resolve to apply."
    }

TOOLS = [
    {
        "name": "davinci_get_status",
        "description": "Inspects active DaVinci Resolve project, timeline name, frame count, and tracks.",
        "inputSchema": { "type": "object", "properties": {} }
    },
    {
        "name": "davinci_sync_markers",
        "description": "Injects all beat cuts, voiceover markers, and hook flags into the active DaVinci Resolve timeline.",
        "inputSchema": { "type": "object", "properties": {} }
    },
    {
        "name": "davinci_add_marker",
        "description": "Adds a specific color-coded marker at a designated frame number in DaVinci Resolve.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "frame": { "type": "integer", "description": "Frame number" },
                "color": { "type": "string", "description": "Color name (Cyan, Yellow, Pink, Green, Red, Blue)" },
                "name": { "type": "string", "description": "Marker label" },
                "note": { "type": "string", "description": "Optional lyric or editorial note" },
                "duration": { "type": "integer", "description": "Duration in frames (default 1)" }
            },
            "required": ["frame"]
        }
    },
    {
        "name": "davinci_import_timeline",
        "description": "Imports a completed FCPXML 1.10 reel into DaVinci Resolve.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": { "type": "string", "description": "Path to project_timeline.fcpxml" }
            },
            "required": ["path"]
        }
    },
    {
        "name": "davinci_export_feedback",
        "description": "Exports the active DaVinci Resolve timeline state (manual trims and edits) to Antigravity for reverse synchronization.",
        "inputSchema": { "type": "object", "properties": {} }
    }
]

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
                "capabilities": { "tools": {} },
                "serverInfo": {
                    "name": "davinci-resolve-mcp",
                    "version": "1.0.0"
                }
            }
        }
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": { "tools": TOOLS }
        }
    elif method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments", {})

        action_map = {
            "davinci_get_status": "get_status",
            "davinci_sync_markers": "sync_markers",
            "davinci_add_marker": "add_marker",
            "davinci_import_timeline": "import_timeline",
            "davinci_export_feedback": "export_timeline"
        }

        action = action_map.get(tool_name)
        if not action:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": { "code": -32601, "message": f"Method {tool_name} not found" }
            }

        if tool_name == "davinci_export_feedback":
            try:
                sys.path.append(r"c:\Users\91947\Videos\.agents")
                from video_editor_core.diff_engine import calculate_timeline_diff
                diff_data = calculate_timeline_diff()
                res = diff_data
            except Exception as e:
                res = send_resolve_command(action, args)
                res["diff_error"] = str(e)
        else:
            res = send_resolve_command(action, args)
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(res, indent=2)
                    }
                ]
            }
        }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": { "code": -32601, "message": f"Unsupported method: {method}" }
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
        except Exception as e:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": { "code": -32700, "message": str(e) }
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
