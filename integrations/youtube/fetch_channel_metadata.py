import json
import subprocess
import os
import sys
import argparse
from datetime import datetime

CHANNELS_JSON_PATH = os.path.join(os.path.dirname(__file__), "channels.json")

def load_registry():
    if os.path.exists(CHANNELS_JSON_PATH):
        try:
            with open(CHANNELS_JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "version": "1.0.0",
        "last_updated": None,
        "connection_status": {
            "public_extractor": "connected",
            "python_mcp_server": "configured (OAuth pending)",
            "npx_mcp_server": "unavailable (Node.js not in PATH)"
        },
        "channels": []
    }

def fetch_channel(handle_or_url):
    clean = handle_or_url.strip()
    if clean.startswith("http"):
        url = clean if "/shorts" in clean else f"{clean.rstrip('/')}/shorts"
    else:
        handle = clean if clean.startswith("@") else f"@{clean}"
        url = f"https://www.youtube.com/{handle}/shorts"

    print(f"[*] Querying YouTube metadata for {clean} -> {url}...")
    cmd = [sys.executable, "-m", "yt_dlp", "--dump-single-json", "--flat-playlist", url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        print(f"[!] Warning: Query with /shorts failed. Trying base channel URL...")
        base_url = url.replace("/shorts", "")
        cmd = [sys.executable, "-m", "yt_dlp", "--dump-single-json", "--flat-playlist", base_url]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print(f"[ERROR] Could not fetch channel: {res.stderr[:200]}")
            return None

    try:
        return json.loads(res.stdout)
    except Exception as e:
        print(f"[ERROR] JSON decode error: {e}")
        return None

def save_channel_data(data, handle_alias=None):
    if not data:
        return None
        
    shorts = []
    for e in data.get("entries", []):
        sid = e.get("id")
        if sid:
            shorts.append({
                "id": sid,
                "title": e.get("title", "Untitled"),
                "url": f"https://www.youtube.com/shorts/{sid}",
                "views": e.get("view_count", 0),
                "duration": e.get("duration")
            })

    channel_info = {
        "channel_title": data.get("channel") or data.get("uploader") or "Unknown Channel",
        "handle": handle_alias or data.get("uploader_id") or data.get("id"),
        "channel_id": data.get("channel_id") or data.get("id"),
        "channel_url": data.get("channel_url") or data.get("uploader_url") or data.get("webpage_url"),
        "subscribers": data.get("channel_follower_count"),
        "total_shorts_detected": len(shorts),
        "description": data.get("description", ""),
        "tags": data.get("tags", []),
        "shorts": shorts
    }
    
    registry = load_registry()
    registry["last_updated"] = datetime.now().isoformat()
    
    # Replace existing or append
    existing_idx = None
    for idx, ch in enumerate(registry["channels"]):
        if ch.get("channel_id") == channel_info["channel_id"] or ch.get("handle") == channel_info["handle"]:
            existing_idx = idx
            break
            
    if existing_idx is not None:
        registry["channels"][existing_idx] = channel_info
        print(f"[OK] Updated channel '{channel_info['channel_title']}' in registry.")
    else:
        registry["channels"].append(channel_info)
        print(f"[OK] Added new channel '{channel_info['channel_title']}' to registry.")

    with open(CHANNELS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)

    return channel_info

def main():
    parser = argparse.ArgumentParser(description="YouTube Channel Registry Manager")
    parser.add_argument("--add", help="Add or update a channel by handle (e.g. @dishaMilHiGayi) or URL")
    parser.add_argument("--list", action="store_true", help="List all tracked channels in registry")
    parser.add_argument("--refresh", action="store_true", help="Refresh all registered channels from YouTube")

    args = parser.parse_args()

    if args.add:
        data = fetch_channel(args.add)
        save_channel_data(data, handle_alias=args.add if args.add.startswith("@") else f"@{args.add}")
    elif args.refresh:
        reg = load_registry()
        print(f"Refreshing {len(reg.get('channels', []))} channels...")
        for ch in reg.get("channels", []):
            target = ch.get("handle") or ch.get("channel_url")
            data = fetch_channel(target)
            save_channel_data(data, handle_alias=ch.get("handle"))
    elif args.list:
        reg = load_registry()
        channels = reg.get("channels", [])
        print(f"\nTracked Channels ({len(channels)}):")
        for i, ch in enumerate(channels, 1):
            print(f" {i}. {ch['channel_title']} ({ch['handle']}) | ID: {ch['channel_id']} | Subs: {ch['subscribers']} | Shorts: {ch['total_shorts_detected']}")
    else:
        # Default behavior: Refresh default channel if empty, else list
        reg = load_registry()
        if not reg.get("channels"):
            data = fetch_channel("@dishaMilHiGayi")
            save_channel_data(data, handle_alias="@dishaMilHiGayi")
        else:
            parser.print_help()

if __name__ == "__main__":
    main()
