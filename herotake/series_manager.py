"""
HeroTake Series & Point-Video Architecture Manager
--------------------------------------------------
Supports two canonical project layouts:
1. Standalone: Videos/<Channel>/<Project_Name>/ (flat layout with raw_clips/)
2. Series:     Videos/<Channel>/<Series_Slug>/
               ├── project_type.json
               ├── raw_clips/                # ONE purge-ready pool of all raw footage
               ├── temp_keyframes/           # Extracted ONCE across all clips
               ├── keyframe_manifest.json    # Shared manifest for episodes & point videos
               ├── master_clip_catalog.json  # Shared sub-clip catalog (location/day/tags)
               ├── series_plan.json          # Episodes + point videos + funnel routing
               ├── series_overview.html      # Visual trip overview board
               ├── episodes/EPXX_<slug>/     # Full episodes (zero duplicated raw/keyframes)
               └── point_videos/<cat>_<slug>/# Dedicated Shorts/Reels carrying traffic to EPXX

Default Point-Video Channel Routing:
- restaurant, cafe, food, bakery, street_food -> Chop Chop Ready ("chopchop", chili_bistro)
  (cross-channel funnel via description, pinned comment & collab tag back to Disha EPXX)
- stay, homestay, hotel, attraction, viewpoint, transit, experience -> Disha Mil Hi Gayi ("disha", everyday_gold)
  (same-channel native YouTube Shorts "Related Video" pill -> EPXX)
"""

from __future__ import annotations

import csv
import html
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

FOOD_CATEGORIES = {"restaurant", "cafe", "food", "bakery", "street_food", "dining"}
SERIES_MARKER_FILES = ("project_type.json", "series_plan.json")
SERIES_CONTAINER_DIRS = ("episodes", "point_videos")


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json_atomic(path: str | Path, data: Any) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    return str(p)


def is_series_root(directory: str | Path) -> bool:
    """Returns True if directory is the root of a HeroTake Series project."""
    d = Path(directory)
    if not d.is_dir():
        return False
    pt = d / "project_type.json"
    if pt.exists():
        data = _read_json(pt, {})
        if isinstance(data, dict) and data.get("type") == "series":
            return True
    return (d / "series_plan.json").exists()


def find_series_root(directory: str | Path) -> Optional[Path]:
    """
    Finds the Series root if directory is a series root, or inside
    episodes/<EP>/ or point_videos/<slug>/.
    """
    d = Path(directory).resolve()
    candidates = [d]
    if d.parent != d:
        candidates.append(d.parent)
    if d.parent.parent != d.parent:
        candidates.append(d.parent.parent)
    for cand in candidates:
        if is_series_root(cand):
            return cand
    return None


def default_routing_for_category(category: str, series_channel: str = "disha") -> Dict[str, str]:
    """
    Determines target channel, overlay preset, and YouTube funnel mode for a point video.
    Per creator constitution: food/restaurant/cafe point videos route to Chop Chop Ready.
    """
    cat = (category or "experience").strip().lower()
    if cat in FOOD_CATEGORIES:
        target_ch = "chopchop"
        preset = "chili_bistro"
    else:
        target_ch = series_channel or "disha"
        preset = "everyday_gold" if target_ch == "disha" else "chili_bistro"

    funnel_mode = "native_related_video" if target_ch == series_channel else "cross_channel_collab"
    return {
        "target_channel": target_ch,
        "style_preset": preset,
        "funnel_mode": funnel_mode,
    }


def resolve_series_context(project_dir: str | Path) -> Dict[str, Any]:
    """
    Inspects project_dir and returns unified paths for raw clips, shared keyframes,
    manifest, master catalog, and episode/point-video metadata when inside a Series.
    """
    d = Path(project_dir).resolve()
    series_root = find_series_root(d)
    if not series_root:
        return {
            "is_series": False,
            "is_series_child": False,
            "series_root": None,
            "item_type": "standalone",
            "item_id": d.name,
            "raw_clips_dir": str(d / "raw_clips"),
            "keyframes_dir": str(d / "temp_keyframes"),
            "manifest_path": str(d / "keyframe_manifest.json"),
            "catalog_path": str(d / "master_clip_catalog.json"),
            "plan_path": None,
            "meta": None,
        }

    is_child = d != series_root
    item_type = "series_root"
    meta = None
    if is_child:
        parent_name = d.parent.name.lower()
        if parent_name == "episodes":
            item_type = "episode"
            meta = _read_json(d / "episode_meta.json", {})
        elif parent_name == "point_videos":
            item_type = "point_video"
            meta = _read_json(d / "point_meta.json", {})

    return {
        "is_series": True,
        "is_series_child": is_child,
        "series_root": str(series_root),
        "item_type": item_type,
        "item_id": d.name,
        "raw_clips_dir": str(series_root / "raw_clips"),
        "keyframes_dir": str(series_root / "temp_keyframes"),
        "manifest_path": str(series_root / "keyframe_manifest.json"),
        "catalog_path": str(series_root / "master_clip_catalog.json"),
        "plan_path": str(series_root / "series_plan.json"),
        "meta": meta,
    }


def _rel_path(from_dir: Path, to_path: Path) -> str:
    return os.path.relpath(str(to_path), str(from_dir)).replace("\\", "/")


def init_series(
    series_dir: str | Path,
    channel: str = "disha",
    title: Optional[str] = None,
    move_raw_clips: bool = True,
) -> Dict[str, Any]:
    """
    Initializes a directory as a HeroTake Series project:
    - Creates raw_clips/, episodes/, point_videos/
    - Optionally moves root-level .mp4/.mov files into raw_clips/
    - Creates project_type.json & series_plan.json if missing
    """
    root = Path(series_dir).resolve()
    raw_dir = root / "raw_clips"
    episodes_dir = root / "episodes"
    points_dir = root / "point_videos"
    raw_dir.mkdir(parents=True, exist_ok=True)
    episodes_dir.mkdir(parents=True, exist_ok=True)
    points_dir.mkdir(parents=True, exist_ok=True)

    moved_count = 0
    if move_raw_clips:
        for entry in list(root.iterdir()):
            if not entry.is_file():
                continue
            low = entry.name.lower()
            if low.endswith((".mp4", ".mov")) and not low.startswith(("master_", "temp_", "full_preview", ".")):
                dest = raw_dir / entry.name
                if not dest.exists():
                    shutil.move(str(entry), str(dest))
                    moved_count += 1

    series_slug = root.name.lower().replace(" ", "_")
    pt_path = root / "project_type.json"
    pt_data = _read_json(pt_path, None) or {
        "type": "series",
        "series_slug": series_slug,
        "title": title or root.name,
        "channel": channel,
        "layout_version": "1.0",
        "raw_clips_dir": "raw_clips",
        "keyframes_dir": "temp_keyframes",
        "manifest_file": "keyframe_manifest.json",
        "catalog_file": "master_clip_catalog.json",
        "plan_file": "series_plan.json",
        "episodes_dir": "episodes",
        "point_videos_dir": "point_videos",
        "food_point_default_channel": "chopchop",
        "created_at": _now_iso(),
    }
    _write_json_atomic(pt_path, pt_data)

    plan_path = root / "series_plan.json"
    plan_data = _read_json(plan_path, None) or {
        "schema": "herotake_series_plan_v1",
        "series_slug": series_slug,
        "title": title or root.name,
        "channel": channel,
        "updated_at": _now_iso(),
        "shared_sources": {
            "raw_clips_dir": "raw_clips",
            "keyframes_dir": "temp_keyframes",
            "keyframe_manifest": "keyframe_manifest.json",
            "master_clip_catalog": "master_clip_catalog.json",
        },
        "channel_routing_policy": {
            "episodes": channel,
            "stay_attraction_transit_points": channel,
            "restaurant_cafe_food_points": "chopchop",
        },
        "episodes": [],
        "point_videos": [],
    }
    _write_json_atomic(plan_path, plan_data)

    return {
        "series_root": str(root),
        "raw_clips_moved": moved_count,
        "raw_clips_total": sum(
            1 for f in raw_dir.iterdir()
            if f.is_file() and f.suffix.lower() in (".mp4", ".mov")
        ),
        "project_type_path": str(pt_path),
        "series_plan_path": str(plan_path),
    }


def _load_plan(series_dir: str | Path) -> Dict[str, Any]:
    root = Path(series_dir).resolve()
    plan_path = root / "series_plan.json"
    if not plan_path.exists():
        init_series(root, move_raw_clips=False)
    return _read_json(plan_path, {})


def _save_plan(series_dir: str | Path, plan: Dict[str, Any]) -> str:
    root = Path(series_dir).resolve()
    plan["updated_at"] = _now_iso()
    return _write_json_atomic(root / "series_plan.json", plan)


def spawn_episode(
    series_dir: str | Path,
    episode_id: str,
    title: str = "",
    aspect: str = "16:9",
    target_sec: int = 720,
    locations: Optional[List[str]] = None,
    clips: Optional[List[str]] = None,
    channel: Optional[str] = None,
    notes: str = "",
) -> Dict[str, Any]:
    """Creates episodes/<episode_id>/ wired to the shared series root sources."""
    root = Path(series_dir).resolve()
    plan = _load_plan(root)
    ep_channel = channel or plan.get("channel", "disha")

    ep_dir = root / "episodes" / episode_id
    (ep_dir / "Deliveries").mkdir(parents=True, exist_ok=True)

    meta = {
        "schema": "herotake_episode_meta_v1",
        "item_type": "episode",
        "id": episode_id,
        "title": title or episode_id.replace("_", " "),
        "channel": ep_channel,
        "aspect": aspect,
        "target_sec": target_sec,
        "locations": locations or [],
        "clips": clips or [],
        "clip_count": len(clips or []),
        "notes": notes,
        "shared_raw_clips": _rel_path(ep_dir, root / "raw_clips"),
        "shared_keyframes": _rel_path(ep_dir, root / "temp_keyframes"),
        "shared_manifest": _rel_path(ep_dir, root / "keyframe_manifest.json"),
        "shared_catalog": _rel_path(ep_dir, root / "master_clip_catalog.json"),
        "updated_at": _now_iso(),
    }
    _write_json_atomic(ep_dir / "episode_meta.json", meta)

    entry = {
        "id": episode_id,
        "title": meta["title"],
        "path": f"episodes/{episode_id}",
        "channel": ep_channel,
        "aspect": aspect,
        "target_sec": target_sec,
        "locations": meta["locations"],
        "clip_count": meta["clip_count"],
        "clips": meta["clips"],
        "notes": notes,
    }
    episodes = plan.setdefault("episodes", [])
    for idx, existing in enumerate(episodes):
        if existing.get("id") == episode_id:
            episodes[idx] = entry
            break
    else:
        episodes.append(entry)
    _save_plan(root, plan)
    return meta


def spawn_point_video(
    series_dir: str | Path,
    point_id: str,
    category: str = "stay",
    title: str = "",
    aspect: str = "9:16",
    target_sec: int = 38,
    target_channel: Optional[str] = None,
    style_preset: Optional[str] = None,
    funnel_target_episode: Optional[str] = None,
    cta_hook: str = "",
    filter_tags: Optional[List[str]] = None,
    clips: Optional[List[str]] = None,
    notes: str = "",
) -> Dict[str, Any]:
    """Creates point_videos/<point_id>/ wired to shared series root + funnel routing."""
    root = Path(series_dir).resolve()
    plan = _load_plan(root)
    series_channel = plan.get("channel", "disha")

    routing = default_routing_for_category(category, series_channel=series_channel)
    ch = target_channel or routing["target_channel"]
    preset = style_preset or routing["style_preset"]
    funnel_mode = "native_related_video" if ch == series_channel else "cross_channel_collab"

    pv_dir = root / "point_videos" / point_id
    (pv_dir / "Deliveries").mkdir(parents=True, exist_ok=True)

    meta = {
        "schema": "herotake_point_video_meta_v1",
        "item_type": "point_video",
        "id": point_id,
        "category": category.lower(),
        "title": title or point_id.replace("_", " "),
        "source_series_channel": series_channel,
        "target_channel": ch,
        "aspect": aspect,
        "target_sec": target_sec,
        "style_preset": preset,
        "funnel_target_episode": funnel_target_episode,
        "funnel_mode": funnel_mode,
        "cta_hook": cta_hook,
        "filter_tags": filter_tags or [],
        "clips": clips or [],
        "clip_count": len(clips or []),
        "notes": notes,
        "shared_raw_clips": _rel_path(pv_dir, root / "raw_clips"),
        "shared_keyframes": _rel_path(pv_dir, root / "temp_keyframes"),
        "shared_manifest": _rel_path(pv_dir, root / "keyframe_manifest.json"),
        "shared_catalog": _rel_path(pv_dir, root / "master_clip_catalog.json"),
        "updated_at": _now_iso(),
    }
    _write_json_atomic(pv_dir / "point_meta.json", meta)

    entry = {
        "id": point_id,
        "category": meta["category"],
        "title": meta["title"],
        "path": f"point_videos/{point_id}",
        "target_channel": ch,
        "aspect": aspect,
        "target_sec": target_sec,
        "style_preset": preset,
        "funnel_target_episode": funnel_target_episode,
        "funnel_mode": funnel_mode,
        "cta_hook": cta_hook,
        "filter_tags": meta["filter_tags"],
        "clip_count": meta["clip_count"],
        "clips": meta["clips"],
        "notes": notes,
    }
    points = plan.setdefault("point_videos", [])
    for idx, existing in enumerate(points):
        if existing.get("id") == point_id:
            points[idx] = entry
            break
    else:
        points.append(entry)
    _save_plan(root, plan)
    return meta


def filter_clips_by_tags(series_dir: str | Path, tags: List[str]) -> List[str]:
    """Returns clip filenames from master_clip_catalog.json matching ANY given tag."""
    root = Path(series_dir).resolve()
    catalog = _read_json(root / "master_clip_catalog.json", {})
    if not catalog or not tags:
        return []
    wanted = {t.strip().lower() for t in tags if t.strip()}
    matched: List[str] = []
    for fname, entry in catalog.items():
        entry_tags = {str(t).strip().lower() for t in entry.get("point_tags", [])}
        ep = str(entry.get("episode_id", "")).strip().lower()
        loc = str(entry.get("location", "")).strip().lower()
        if entry_tags.intersection(wanted) or ep in wanted or loc in wanted:
            matched.append(fname)
    matched.sort()
    return matched


def get_series_status(series_dir: str | Path) -> Dict[str, Any]:
    root = Path(series_dir).resolve()
    raw_dir = root / "raw_clips"
    raw_files = (
        [f for f in raw_dir.iterdir() if f.is_file() and f.suffix.lower() in (".mp4", ".mov")]
        if raw_dir.exists() else []
    )
    kf_dir = root / "temp_keyframes"
    kf_pages = len(list(kf_dir.rglob("*.jpg"))) + len(list(kf_dir.rglob("*.png"))) if kf_dir.exists() else 0
    plan = _read_json(root / "series_plan.json", {})
    catalog = _read_json(root / "master_clip_catalog.json", {})
    return {
        "series_root": str(root),
        "title": plan.get("title", root.name),
        "channel": plan.get("channel", "disha"),
        "raw_clips_count": len(raw_files),
        "raw_clips_size_gb": round(sum(f.stat().st_size for f in raw_files) / (1024 ** 3), 2),
        "keyframe_manifest_exists": (root / "keyframe_manifest.json").exists(),
        "keyframe_sheets_count": kf_pages,
        "catalog_clips_count": len(catalog) if isinstance(catalog, dict) else 0,
        "episodes_count": len(plan.get("episodes", [])),
        "point_videos_count": len(plan.get("point_videos", [])),
        "episodes": plan.get("episodes", []),
        "point_videos": plan.get("point_videos", []),
    }


def render_series_overview_html(series_dir: str | Path) -> str:
    """Renders <Series_Dir>/series_overview.html summarizing raw pool, episodes & point videos."""
    root = Path(series_dir).resolve()
    st = get_series_status(root)
    title = html.escape(str(st["title"]))

    ep_rows = []
    for ep in st["episodes"]:
        ep_rows.append(
            f"""
            <tr>
              <td><strong>{html.escape(ep.get('id',''))}</strong><div class="sub">{html.escape(ep.get('title',''))}</div></td>
              <td><span class="badge disha">@{html.escape(ep.get('channel','disha'))}</span></td>
              <td>{html.escape(ep.get('aspect','16:9'))}</td>
              <td>{int(ep.get('clip_count', len(ep.get('clips', []))))} clips</td>
              <td><span class="locs">{html.escape(', '.join(ep.get('locations', [])))}</span></td>
            </tr>"""
        )

    pv_rows = []
    for pv in st["point_videos"]:
        ch = pv.get("target_channel", "disha")
        ch_badge = "chopchop" if ch == "chopchop" else "disha"
        ch_label = "@chopchopready" if ch == "chopchop" else "@dishaMilHiGayi"
        funnel = (
            "Native Related Video"
            if pv.get("funnel_mode") == "native_related_video"
            else "Cross-Channel Collab + Pinned Link"
        )
        pv_rows.append(
            f"""
            <tr>
              <td><strong>{html.escape(pv.get('id',''))}</strong><div class="sub">{html.escape(pv.get('title',''))}</div></td>
              <td><span class="badge cat">{html.escape(pv.get('category',''))}</span></td>
              <td><span class="badge {ch_badge}">{ch_label}</span></td>
              <td>{int(pv.get('clip_count', len(pv.get('clips', []))))} clips</td>
              <td>{html.escape(pv.get('style_preset',''))}</td>
              <td><strong>{html.escape(str(pv.get('funnel_target_episode') or '-'))}</strong><div class="sub">{html.escape(funnel)}</div></td>
            </tr>"""
        )

    kf_state = f"{st['keyframe_sheets_count']} sheets" if st["keyframe_manifest_exists"] else "Pending Stage 0 extract"
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title} — HeroTake Series Overview</title>
  <style>
    :root {{ --bg:#0f1115; --card:#171a21; --line:#272c38; --text:#eef1f6; --muted:#9aa3b2; --gold:#f6d34a; --chili:#ff6a4d; --teal:#4cd3c2; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:28px; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }}
    h1 {{ margin:0 0 6px; font-size:26px; letter-spacing:-0.02em; }}
    .subhead {{ color:var(--muted); margin-bottom:22px; font-size:14px; }}
    .stats {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:24px; }}
    .stat {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }}
    .stat .label {{ font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted); }}
    .stat .val {{ font-size:22px; font-weight:700; margin-top:4px; }}
    section {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px; margin-bottom:18px; }}
    h2 {{ margin:0 0 12px; font-size:17px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; }}
    th, td {{ text-align:left; padding:10px 8px; border-bottom:1px solid var(--line); vertical-align:top; }}
    th {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.06em; }}
    .sub {{ color:var(--muted); font-size:12px; margin-top:2px; }}
    .locs {{ color:#c8d0de; font-size:12px; }}
    .badge {{ display:inline-block; padding:3px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
    .badge.disha {{ background:rgba(246,211,74,.14); color:var(--gold); border:1px solid rgba(246,211,74,.35); }}
    .badge.chopchop {{ background:rgba(255,106,77,.14); color:var(--chili); border:1px solid rgba(255,106,77,.35); }}
    .badge.cat {{ background:rgba(76,211,194,.12); color:var(--teal); border:1px solid rgba(76,211,194,.3); text-transform:capitalize; }}
    .note {{ font-size:12px; color:var(--muted); margin-top:10px; }}
  </style>
</head>
<body>
  <h1>{title}</h1>
  <div class="subhead">HeroTake Series Architecture · Shared <code>raw_clips/</code> + One-Time Frame Extraction · Funnel Routing Active</div>

  <div class="stats">
    <div class="stat"><div class="label">Shared Raw Clips</div><div class="val">{st['raw_clips_count']}</div><div class="sub">{st['raw_clips_size_gb']} GB (purge-ready)</div></div>
    <div class="stat"><div class="label">Cataloged Clips</div><div class="val">{st['catalog_clips_count']}</div><div class="sub">master_clip_catalog.json</div></div>
    <div class="stat"><div class="label">Shared Keyframes</div><div class="val">{html.escape(kf_state)}</div><div class="sub">Extracted once for all outputs</div></div>
    <div class="stat"><div class="label">Full Episodes</div><div class="val">{st['episodes_count']}</div><div class="sub">episodes/</div></div>
    <div class="stat"><div class="label">Point Videos</div><div class="val">{st['point_videos_count']}</div><div class="sub">point_videos/</div></div>
  </div>

  <section>
    <h2>Full Episodes (<code>episodes/</code>)</h2>
    <table>
      <thead><tr><th>Episode</th><th>Channel</th><th>Aspect</th><th>Pool</th><th>Included Locations</th></tr></thead>
      <tbody>{''.join(ep_rows) or '<tr><td colspan="5">No episodes defined yet.</td></tr>'}</tbody>
    </table>
  </section>

  <section>
    <h2>Dedicated Point / Spoke Videos (<code>point_videos/</code>)</h2>
    <table>
      <thead><tr><th>Point Video</th><th>Category</th><th>Target Channel</th><th>Pool</th><th>Preset</th><th>Funnel Target</th></tr></thead>
      <tbody>{''.join(pv_rows) or '<tr><td colspan="6">No point videos defined yet.</td></tr>'}</tbody>
    </table>
    <div class="note">Routing rule: Restaurant / Cafe / Food point videos publish to <strong>@chopchopready</strong> (with cross-channel Disha credit & pinned episode link). Stay / Attraction / Transit point videos publish to <strong>@dishaMilHiGayi</strong> (with native YouTube Shorts Related Video pill linking to the matching full episode).</div>
  </section>
</body>
</html>
"""
    out_path = root / "series_overview.html"
    out_path.write_text(doc, encoding="utf-8")
    return str(out_path)
