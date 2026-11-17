import os
import sys
import json
import argparse
import subprocess
import re
import numpy as np

try:
    from .config import FFMPEG_PATH, FFPROBE_PATH
except ImportError:
    FFMPEG_PATH = "ffmpeg"
    FFPROBE_PATH = "ffprobe"

def get_vault_dir():
    user_videos = os.path.join(os.path.expanduser("~"), "Videos", "Audio_Library")
    if os.path.exists(user_videos):
        return user_videos
    # Fallback to local package directory
    return os.path.dirname(os.path.abspath(__file__))

VAULT_DIR = get_vault_dir()
CATALOG_FILE = os.path.join(VAULT_DIR, "bgm_catalog.json")

def load_catalog():
    if os.path.exists(CATALOG_FILE):
        with open(CATALOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"library_version": "2.0", "total_tracks": 0, "tracks": []}

def save_catalog(cat):
    cat["total_tracks"] = len(cat["tracks"])
    with open(CATALOG_FILE, "w", encoding="utf-8") as f:
        json.dump(cat, f, indent=2)

def analyze_audio_file(file_path):
    probe_cmd = [
        FFPROBE_PATH, "-v", "error", "-show_entries",
        "format=duration,bit_rate:stream=sample_rate,channels",
        "-of", "json", file_path
    ]
    res = subprocess.run(probe_cmd, capture_output=True, text=True)
    pdata = json.loads(res.stdout) if res.returncode == 0 else {}
    
    dur = float(pdata.get("format", {}).get("duration", 0))
    bitrate = int(pdata.get("format", {}).get("bit_rate", 0)) // 1000
    sr = int(pdata.get("streams", [{}])[0].get("sample_rate", 44100))
    channels = int(pdata.get("streams", [{}])[0].get("channels", 2))
    
    loud_cmd = [
        FFMPEG_PATH, "-i", file_path, "-af", "ebur128=framelog=verbose",
        "-f", "null", "-"
    ]
    lres = subprocess.run(loud_cmd, capture_output=True, text=True)
    lufs_m = re.findall(r'I:\s+([-\d\.]+)\s+LUFS', lres.stderr)
    lufs = float(lufs_m[-1]) if lufs_m else -14.0
    
    pcm_cmd = [
        FFMPEG_PATH, "-i", file_path, "-t", "60", "-ac", "1", "-ar", "22050",
        "-f", "f32le", "-"
    ]
    pcm_res = subprocess.run(pcm_cmd, capture_output=True)
    samples = np.frombuffer(pcm_res.stdout, dtype=np.float32)
    
    hop = 512
    frame_len = 1024
    if len(samples) > frame_len:
        num_frames = (len(samples) - frame_len) // hop
        energies = np.array([np.sum(samples[i*hop : i*hop + frame_len]**2) for i in range(num_frames)])
        diff = np.diff(energies)
        onsets = np.maximum(0, diff)
        
        fps = 22050.0 / hop
        min_lag = int(fps * 60.0 / 150.0)
        max_lag = int(fps * 60.0 / 70.0)
        
        corr = np.correlate(onsets - np.mean(onsets), onsets - np.mean(onsets), mode='full')
        corr = corr[len(onsets)-1:]
        if len(corr) > max_lag:
            peak_lag = min_lag + np.argmax(corr[min_lag:max_lag])
            bpm = (fps * 60.0) / peak_lag
        else:
            bpm = 100.0
            
        chunk_sec = 0.5
        chunk_len = int(chunk_sec * fps)
        sec_energies = [np.mean(energies[i*chunk_len : (i+1)*chunk_len]) for i in range(len(energies) // chunk_len)]
        
        drop_sec = 0.0
        max_jump = 0.0
        for i in range(int(4.0 / chunk_sec), min(len(sec_energies)-1, int(25.0 / chunk_sec))):
            jump = sec_energies[i] / (sec_energies[i-1] + 1e-4)
            if jump > max_jump and sec_energies[i] > np.median(sec_energies):
                max_jump = jump
                drop_sec = i * chunk_sec
    else:
        bpm = 100.0
        drop_sec = 0.0
        
    return {
        "duration_sec": round(dur, 2),
        "bitrate_kbps": bitrate,
        "sample_rate": sr,
        "channels": channels,
        "integrated_lufs": lufs,
        "bpm": round(bpm, 1),
        "primary_beat_drop_sec": round(drop_sec, 2)
    }

def scan_and_update():
    cat = load_catalog()
    existing_paths = {os.path.normpath(t["absolute_path"]) for t in cat.get("tracks", [])}
    new_found = 0
    for root, dirs, files in os.walk(VAULT_DIR):
        if root == VAULT_DIR:
            continue
        rel_folder = os.path.basename(root)
        for f in files:
            if f.lower().endswith(('.mp3', '.wav', '.flac', '.m4a')):
                full_p = os.path.normpath(os.path.join(root, f))
                if full_p not in existing_paths:
                    print(f"Ingesting new file: {f} in {rel_folder} ...")
                    telemetry = analyze_audio_file(full_p)
                    
                    base = os.path.splitext(f)[0]
                    parts = base.split(" - ")
                    if len(parts) >= 2:
                        artist, title = parts[0].strip(), parts[1].strip()
                    else:
                        artist, title = "Unknown", base.strip()
                        
                    p_num = int(rel_folder[:2]) if rel_folder[:2].isdigit() else 0
                    p_name = rel_folder[3:].replace("_", " ") if p_num > 0 else rel_folder
                    
                    track_record = {
                        "track_id": f"bgm_{len(cat['tracks'])+1:03d}",
                        "pillar_num": p_num,
                        "pillar_name": p_name,
                        "pillar_folder": rel_folder,
                        "title": title,
                        "artist": artist,
                        "genre": p_name,
                        "filename": f,
                        "absolute_path": full_p,
                        "relative_path": os.path.relpath(full_p, VAULT_DIR),
                        "telemetry": telemetry,
                        "mood_tags": [rel_folder.lower(), "creator_bgm"],
                        "ideal_scenes": ["Creator B-roll", "Social Reel"],
                        "license": "Creative Commons / Royalty Free",
                        "attribution_text": f"Music: {title} by {artist}",
                        "channel_affinity": ["Chop Chop Ready", "Disha Mil Hi Gayi"]
                    }
                    cat["tracks"].append(track_record)
                    existing_paths.add(full_p)
                    new_found += 1
                    
    save_catalog(cat)
    print(f"\nScan complete. Added {new_found} new track(s). Total registered: {len(cat['tracks'])}")

def list_tracks(pillar_filter=None, channel_filter=None):
    cat = load_catalog()
    tracks = cat.get("tracks", [])
    
    if pillar_filter:
        pf = str(pillar_filter).lower().strip()
        tracks = [
            t for t in tracks
            if str(t.get("pillar_num")) == pf or pf in t.get("pillar_folder", "").lower() or pf in t.get("pillar_name", "").lower()
        ]
        
    if channel_filter:
        cf = channel_filter.lower().strip()
        tracks = [t for t in tracks if any(cf in ca.lower() for ca in t.get("channel_affinity", []))]
        
    print(f"\n================================================================================")
    print(f"🎵 7-PILLAR AUDIO VAULT ({len(tracks)} Tracks Listed)")
    print(f"================================================================================")
    for t in tracks:
        te = t.get("telemetry", {})
        ca = ", ".join(t.get("channel_affinity", []))
        p_hdr = f"Pillar {t.get('pillar_num')}: {t.get('pillar_name')}"
        print(f"[{t['track_id']}] {t['title']} — {t['artist']}")
        print(f"     Pillar:     {p_hdr} ({t.get('pillar_folder')})")
        print(f"     Channels:   {ca}")
        print(f"     Telemetry:  {te.get('bpm')} BPM | Drop: {te.get('primary_beat_drop_sec')}s | Dur: {te.get('duration_sec')}s | LUFS: {te.get('integrated_lufs')}")
        print(f"     Best For:   {', '.join(t.get('ideal_scenes', []))}")
        print(f"     File:       {t.get('absolute_path')}")
        print(f"--------------------------------------------------------------------------------")

def search_tracks(query):
    cat = load_catalog()
    q = query.lower()
    matches = []
    for t in cat.get("tracks", []):
        affinities = " ".join(t.get("channel_affinity", []))
        search_blob = f"{t['title']} {t['artist']} {t['genre']} {t.get('pillar_name', '')} {affinities} {' '.join(t.get('mood_tags', []))} {' '.join(t.get('ideal_scenes', []))}".lower()
        if q in search_blob:
            matches.append(t)
            
    print(f"\nSearch results for '{query}' ({len(matches)} matches):")
    for t in matches:
        te = t.get("telemetry", {})
        ca = ", ".join(t.get("channel_affinity", []))
        print(f" * [{t['track_id']}] {t['title']} by {t['artist']} ({te.get('bpm')} BPM, Pillar {t.get('pillar_num')}: {t.get('pillar_name')})")
        print(f"   Channels: {ca}")
        print(f"   Path: {t.get('absolute_path')}")

def get_recommended_track(channel="disha", mood="travel", target_bpm=None):
    """
    Returns the optimal background music track recommendation matching channel & scene intent.
    """
    cat = load_catalog()
    tracks = cat.get("tracks", [])
    channel_tracks = [t for t in tracks if any(channel.lower() in ca.lower() for ca in t.get("channel_affinity", []))]
    
    # Filter by mood or pillar
    scored_tracks = []
    for t in channel_tracks:
        score = 0
        search_blob = f"{t['title']} {t['artist']} {t['genre']} {t.get('pillar_name', '')} {' '.join(t.get('mood_tags', []))} {' '.join(t.get('ideal_scenes', []))}".lower()
        if mood.lower() in search_blob:
            score += 10
        if target_bpm:
            bpm_diff = abs(t.get("telemetry", {}).get("bpm", 100.0) - target_bpm)
            score += max(0, 10 - (bpm_diff / 5.0))
        scored_tracks.append((score, t))
        
    scored_tracks.sort(key=lambda x: x[0], reverse=True)
    if scored_tracks:
        return scored_tracks[0][1]
    return tracks[0] if tracks else None
