import os
import json
import time
from datetime import datetime
from pathlib import Path

_DEFAULT_PROJECT_DIR = Path.home() / "Videos" / "AI_Projects"
DEFAULT_CATALOG_PATH = str(_DEFAULT_PROJECT_DIR / "visual_clip_catalog.json")
DEFAULT_STREAM_PATH = str(_DEFAULT_PROJECT_DIR / "visual_clip_audit_stream.jsonl")

def record_clip_audit_batch(
    audits,
    catalog_path=DEFAULT_CATALOG_PATH,
    stream_path=DEFAULT_STREAM_PATH
):
    """
    HIGH-PERFORMANCE BATCH WRITE-THROUGH LOGGER:
    Persists a batch of visual storyboard audits to disk in a single optimized pass.
    
    1. Appends all audit entries to the JSONL stream immediately with atomic fsync (zero loss).
    2. Loads the master JSON catalog once, merges all entries/sub-clips in memory,
       and performs a single atomic replace write.
       
    audits: list of dicts with keys:
      - basename (str)
      - visual_description (str)
      - sub_clip_id (str, optional)
      - storyboard_page (int, optional)
      - subjects (list, optional)
      - actions (list, optional)
      - lighting_weather (str, optional)
      - aesthetic_score (float, optional)
      - stability_score (float, optional)
      - narrative_value (str, optional)
      - audio_usability (str, optional)
      - trim_start_sec (float, optional)
      - trim_duration_sec (float, optional)
      - trim_reason (str, optional)
    """
    if not audits:
        return []

    timestamp_iso = datetime.now().isoformat()
    stream_lines = []
    processed_subs = []

    for item in audits:
        basename = item["basename"]
        sub_clip_id = item.get("sub_clip_id")
        if not sub_clip_id:
            sub_clip_id = f"{os.path.splitext(basename)[0]}_sub01"

        trim_start = float(item.get("trim_start_sec", 0.0))
        trim_dur = float(item["trim_duration_sec"]) if item.get("trim_duration_sec") is not None else None
        trim_end = round(trim_start + trim_dur, 2) if trim_dur is not None else None

        sub_clip_entry = {
            "sub_clip_id": sub_clip_id,
            "storyboard_page": item.get("storyboard_page", 1),
            "audit_timestamp": timestamp_iso,
            "trim_start_sec": trim_start,
            "trim_duration_sec": trim_dur,
            "trim_end_sec": trim_end,
            "visual_description": item.get("visual_description", ""),
            "subjects": item.get("subjects") or [],
            "actions": item.get("actions") or [],
            "lighting_weather": item.get("lighting_weather", ""),
            "scores": {
                "aesthetic_score": item.get("aesthetic_score"),
                "stability_score": item.get("stability_score"),
                "narrative_value": item.get("narrative_value", "b_roll"),
                "audio_usability": item.get("audio_usability", "ambient")
            },
            "notes": item.get("trim_reason", "")
        }

        stream_record = {
            "basename": basename,
            "sub_clip": sub_clip_entry
        }
        stream_lines.append(json.dumps(stream_record, ensure_ascii=False) + "\n")
        processed_subs.append((basename, sub_clip_entry))

    # 1. Immediately append all records to JSONL stream with atomic fsync
    os.makedirs(os.path.dirname(os.path.abspath(stream_path)), exist_ok=True)
    with open(stream_path, "a", encoding="utf-8") as f:
        f.writelines(stream_lines)
        f.flush()
        os.fsync(f.fileno())

    # 2. Update consolidated JSON catalog once in memory
    catalog = {}
    if os.path.exists(catalog_path):
        try:
            with open(catalog_path, "r", encoding="utf-8") as f:
                catalog = json.load(f)
        except Exception:
            catalog = {}

    for basename, sub_clip_entry in processed_subs:
        if basename not in catalog:
            catalog[basename] = {
                "basename": basename,
                "audit_status": "inspected",
                "total_sub_clips": 0,
                "sub_clips": []
            }

        file_entry = catalog[basename]
        file_entry["audit_status"] = "inspected"

        existing_subs = file_entry.get("sub_clips", [])
        updated = False
        for idx, sc in enumerate(existing_subs):
            if sc.get("sub_clip_id") == sub_clip_entry["sub_clip_id"]:
                existing_subs[idx] = sub_clip_entry
                updated = True
                break

        if not updated:
            existing_subs.append(sub_clip_entry)

        file_entry["sub_clips"] = existing_subs
        file_entry["total_sub_clips"] = len(existing_subs)

    # 3. Single atomic file write (temp + replace)
    temp_path = catalog_path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_path, catalog_path)

    return [s[1] for s in processed_subs]

def record_clip_audit(
    basename,
    visual_description,
    sub_clip_id=None,
    storyboard_page=1,
    subjects=None,
    actions=None,
    lighting_weather="",
    aesthetic_score=None,
    stability_score=None,
    narrative_value="b_roll",
    audio_usability="ambient",
    trim_start_sec=0.0,
    trim_duration_sec=None,
    trim_reason="",
    catalog_path=DEFAULT_CATALOG_PATH,
    stream_path=DEFAULT_STREAM_PATH
):
    """
    PROGRESSIVE SINGLE-CLIP WRITE-THROUGH LOGGER:
    Maintains backward compatibility while forwarding to record_clip_audit_batch.
    """
    results = record_clip_audit_batch(
        [{
            "basename": basename,
            "visual_description": visual_description,
            "sub_clip_id": sub_clip_id,
            "storyboard_page": storyboard_page,
            "subjects": subjects,
            "actions": actions,
            "lighting_weather": lighting_weather,
            "aesthetic_score": aesthetic_score,
            "stability_score": stability_score,
            "narrative_value": narrative_value,
            "audio_usability": audio_usability,
            "trim_start_sec": trim_start_sec,
            "trim_duration_sec": trim_duration_sec,
            "trim_reason": trim_reason
        }],
        catalog_path=catalog_path,
        stream_path=stream_path
    )
    return results[0] if results else None

def get_clip_audit(basename, catalog_path=DEFAULT_CATALOG_PATH):
    """
    Returns the file entry including all its sub-clips from disk.
    """
    if not os.path.exists(catalog_path):
        return None
    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)
    return catalog.get(basename)
