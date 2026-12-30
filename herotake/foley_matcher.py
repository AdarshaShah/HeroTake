"""
Auto-Foley Cue Matcher (P3)
---------------------------
Matches storyboard visual descriptions, roles, and transitions against a local
SFX Vault taxonomy to populate Track A3 (SFX_Crunch / Foley) cues, timeline
markers, and <Project_Dir>/foley_cue_sheet.json.
"""

import json
import os
from pathlib import Path

DEFAULT_SFX_VAULT_DIR = str(Path.home() / "Videos" / "Audio_Library" / "SFX_Vault")
AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac")

FOLEY_TAXONOMY = {
    "sizzle": {
        "keywords": ("sizzle", "fry", "pan", "wok", "grill", "tadka", "steam", "hot", "oil"),
        "gain_db": -10.0,
        "label": "Sizzle / Pan Sear",
    },
    "crunch": {
        "keywords": ("crunch", "bite", "crispy", "toast", "crack", "snap", "crust", "crush"),
        "gain_db": -8.0,
        "label": "Crispy Crunch / Bite",
    },
    "pour": {
        "keywords": ("pour", "drizzle", "splash", "tea", "coffee", "chai", "sauce", "liquid"),
        "gain_db": -11.0,
        "label": "Liquid Pour / Drizzle",
    },
    "whoosh": {
        "keywords": ("whip", "swish", "whoosh", "pan", "speed", "transition", "spin", "zoom"),
        "gain_db": -12.0,
        "label": "Transition Whoosh",
    },
    "pop": {
        "keywords": ("pop", "reveal", "hook", "interrupt", "text", "stamp", "ding"),
        "gain_db": -11.0,
        "label": "UI Pop / Hook Impact",
    },
    "engine": {
        "keywords": ("car", "sonet", "drive", "highway", "road", "tunnel", "engine", "traffic"),
        "gain_db": -14.0,
        "label": "Road / Cabin Ambience",
    },
    "footsteps": {
        "keywords": ("walk", "trail", "trek", "stairs", "steps", "path", "stroll"),
        "gain_db": -15.0,
        "label": "Footsteps / Trail",
    },
    "shutter": {
        "keywords": ("camera", "photo", "snap", "selfie", "lens", "focus"),
        "gain_db": -12.0,
        "label": "Camera Shutter / Click",
    },
    "nature": {
        "keywords": ("wind", "breeze", "mountain", "forest", "rain", "mist", "river", "bird", "tea garden"),
        "gain_db": -16.0,
        "label": "Nature / Wind Ambience",
    },
}


def index_local_sfx_vault(project_dir=None, vault_dir=DEFAULT_SFX_VAULT_DIR):
    """Scans project-local sfx_vault/ and global SFX_Vault/ for matching audio files."""
    index = {}
    search_dirs = []
    if project_dir:
        search_dirs.append(os.path.join(os.path.abspath(project_dir), "sfx_vault"))
    if vault_dir:
        search_dirs.append(os.path.abspath(vault_dir))

    for sdir in search_dirs:
        if not os.path.isdir(sdir):
            continue
        for root, _dirs, files in os.walk(sdir):
            for fname in files:
                if not fname.lower().endswith(AUDIO_EXTS):
                    continue
                fpath = os.path.join(root, fname)
                low = fpath.lower()
                for cat, cfg in FOLEY_TAXONOMY.items():
                    if cat in low or any(kw in low for kw in cfg["keywords"]):
                        index.setdefault(cat, fpath)
    return index


def match_foley_cues_for_segments(segments, project_dir=None, fps=60.0, vault_dir=DEFAULT_SFX_VAULT_DIR):
    """
    Inspects each segment's visual_description, scene_description, role, and transition
    to assign Track A3 Foley cues, Resolve Orange markers, and write foley_cue_sheet.json.
    """
    sfx_index = index_local_sfx_vault(project_dir=project_dir, vault_dir=vault_dir)
    int_fps = int(round(fps)) if round(fps) > 0 else 60

    cues = []
    markers = []
    rec_frame = 0

    for idx, seg in enumerate(segments):
        seq = seg.get("sequence", idx + 1)
        dur_sec = float(seg.get("duration_sec", 2.0))
        dur_frames = int(round(dur_sec * int_fps))

        trans = seg.get("transition") or seg.get("transition_out")
        trans_sfx = trans.get("sfx_cue", "") if isinstance(trans, dict) else str(trans or "")
        blob = " ".join([
            str(seg.get("visual_description", "")),
            str(seg.get("scene_description", "")),
            str(seg.get("role", "")),
            str(trans_sfx),
        ]).lower()

        matched_cat = None
        for cat, cfg in FOLEY_TAXONOMY.items():
            if any(kw in blob for kw in cfg["keywords"]):
                matched_cat = cat
                break

        if matched_cat:
            cfg = FOLEY_TAXONOMY[matched_cat]
            sfx_path = sfx_index.get(matched_cat)
            cue = {
                "sequence": seq,
                "category": matched_cat,
                "label": cfg["label"],
                "gain_db": cfg["gain_db"],
                "trigger_frame": rec_frame,
                "trigger_sec": round(rec_frame / float(int_fps), 3),
                "sfx_path": sfx_path,
                "track": "A3: SFX_Crunch",
            }
            seg["foley_cue"] = cue
            cues.append(cue)
            markers.append({
                "frame": rec_frame,
                "time_sec": cue["trigger_sec"],
                "color": "Orange",
                "name": f"SFX: {cfg['label']}",
                "note": f"Track A3 ({cfg['gain_db']} dB)" + (f" | {os.path.basename(sfx_path)}" if sfx_path else " | Vault file needed"),
                "duration": 1,
            })

        rec_frame += dur_frames

    sheet_path = None
    if project_dir:
        os.makedirs(os.path.abspath(project_dir), exist_ok=True)
        sheet_path = os.path.join(os.path.abspath(project_dir), "foley_cue_sheet.json")
        with open(sheet_path, "w", encoding="utf-8") as f:
            json.dump({"cues": cues, "vault_hits": len(sfx_index)}, f, indent=2)

    return cues, markers, sheet_path
