"""
Reference Reel Style Analyzer (HyperFrames `measure` Bridge)
------------------------------------------------------------
Inspects one or more reference videos dropped into `<Project_Dir>/style_reference/`
(or passed via `--input`) using `npx.cmd hyperframes measure` (`probe`, `cuts`,
`look`, and optional `events`) to extract a reusable HeroTake Style Profile:
  - Hook length & pacing tempo (shots, cuts/min, flash/whip accents)
  - Visual look fingerprint (luma, contrast, saturation, warmth, B&W share)
  - Recommended HeroTake Overlay Selector Preset & target cut rhythm
Writes `style_profile.json` (`herotake_style_profile_v1`) and `style_profile.md`.
"""

import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time
from .config import get_npx_cmd, get_hf_env

VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".webm", ".m4v")


def _run_measure(subcmd, video_path, extra_args=None, timeout_sec=120):
    npx_cmd = get_npx_cmd()
    if not npx_cmd:
        return None, "npx.cmd/npx not found"
    cmd = [npx_cmd, "--yes", "hyperframes", "measure", subcmd, os.path.abspath(video_path)]
    if extra_args:
        cmd.extend(extra_args)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=get_hf_env(),
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        return None, f"hyperframes measure {subcmd} timed out after {timeout_sec}s"
    except Exception as exc:
        return None, str(exc)

    raw = (proc.stdout or "").strip()
    if not raw:
        return None, (proc.stderr or f"Empty output from measure {subcmd}").strip()
    try:
        data = json.loads(raw)
        return data, None
    except Exception as exc:
        return None, f"Invalid JSON from measure {subcmd}: {exc}"


def discover_reference_videos(project_dir, explicit_input=None):
    """Finds reference reel files from --input or <Project_Dir>/style_reference/."""
    if explicit_input:
        abs_in = os.path.abspath(explicit_input)
        if os.path.isfile(abs_in):
            return [abs_in]
        if os.path.isdir(abs_in):
            return sorted(
                os.path.join(abs_in, f)
                for f in os.listdir(abs_in)
                if f.lower().endswith(VIDEO_EXTS)
            )
        return []

    base = os.path.abspath(project_dir)
    for folder in (
        "style_reference",
        "references",
        os.path.join("_STYLE_REFERENCES", "Video"),
        "_STYLE_REFERENCES",
    ):
        d = os.path.join(base, folder)
        if os.path.isdir(d):
            vids = sorted(
                os.path.join(d, f)
                for f in os.listdir(d)
                if f.lower().endswith(VIDEO_EXTS)
            )
            if vids:
                return vids
    return []


def _recommend_preset(look):
    """Maps measured luma/contrast/saturation/warmth to a HeroTake Overlay Selector Preset."""
    luma = float(look.get("luma") or 50.0)
    contrast = float(look.get("contrast") or 50.0)
    sat = float(look.get("saturation") or 0.35)
    warmth = float(look.get("warmth") or 0.0)

    if luma < 45.0 and sat >= 0.45:
        return ("arcade_cafe" if warmth >= 6.0 else "tokyo_cobalt", "Dark, saturated frames pair best with glowing accent highlights.")
    if luma < 48.0 and contrast >= 55.0:
        return ("everyday_gold" if warmth >= 4.0 else "quiet_luxury", "Moody high-contrast framing suits crisp white/gold editorial tuck.")
    if warmth >= 10.0 and sat >= 0.40:
        return ("chili_bistro", "Warm rich tones align cleanly with bold food/bistro accents.")
    if warmth >= 6.0:
        return ("road_trip", "Warm natural daylight pairs with travel editorial typography.")
    if warmth <= -5.0:
        return ("tokyo_cobalt", "Cool ambient grading matches clean cobalt highlights.")
    if sat <= 0.28:
        return ("quiet_luxury", "Muted editorial palette pairs with minimal satin accents.")
    return ("everyday_gold", "Balanced visual profile fits the signature Everyday Gold look.")


def _classify_mood(look):
    luma = float(look.get("luma") or 50.0)
    warmth = float(look.get("warmth") or 0.0)
    sat = float(look.get("saturation") or 0.35)
    tone = "Moody/Dark" if luma < 46 else ("Bright/Airy" if luma > 68 else "Balanced")
    temp = "Warm" if warmth >= 6 else ("Cool" if warmth <= -5 else "Neutral")
    chroma = "Rich" if sat >= 0.42 else ("Muted" if sat <= 0.25 else "Natural")
    return f"{tone}, {temp}, {chroma}"


def analyze_reference_reel(video_path, include_events=False, timeout_sec=120):
    """Runs hyperframes measure (probe, cuts, look, optional events) on one reel."""
    abs_path = os.path.abspath(video_path)
    if not os.path.isfile(abs_path):
        return {"status": "error", "message": f"Reference video not found: {abs_path}"}

    probe, p_err = _run_measure("probe", abs_path, timeout_sec=timeout_sec)
    if not probe or not probe.get("ok"):
        return {"status": "error", "video": abs_path, "message": p_err or "probe failed"}

    cuts_data, c_err = _run_measure("cuts", abs_path, timeout_sec=timeout_sec)
    look_data, l_err = _run_measure("look", abs_path, timeout_sec=timeout_sec)
    events_data = None
    if include_events:
        events_data, _ = _run_measure("events", abs_path, extra_args=["--map"], timeout_sec=timeout_sec)

    duration = float(probe.get("duration") or 0.0)
    shots = (cuts_data or {}).get("shots") or []
    hard_cuts = (cuts_data or {}).get("cuts") or []
    not_cuts = (cuts_data or {}).get("not_cuts") or []
    shot_durs = [float(s.get("seconds", 0.0)) for s in shots if float(s.get("seconds", 0.0)) > 0]

    hook_sec = round(shot_durs[0], 2) if shot_durs else round(min(2.5, duration), 2)
    avg_shot = round(statistics.mean(shot_durs), 2) if shot_durs else round(duration, 2)
    med_shot = round(statistics.median(shot_durs), 2) if shot_durs else round(duration, 2)
    cuts_per_min = round((len(hard_cuts) / duration) * 60.0, 1) if duration > 0 else 0.0

    look = {
        "luma": (look_data or {}).get("luma"),
        "contrast": (look_data or {}).get("contrast"),
        "saturation": (look_data or {}).get("saturation"),
        "bw_share": (look_data or {}).get("bw_share"),
        "warmth": (look_data or {}).get("warmth"),
    }
    preset_key, preset_reason = _recommend_preset(look)

    return {
        "status": "ok",
        "video": abs_path,
        "filename": os.path.basename(abs_path),
        "probe": {
            "width": probe.get("width"),
            "height": probe.get("height"),
            "fps": probe.get("fps"),
            "duration_sec": round(duration, 3),
            "codec": probe.get("codec"),
            "hdr": probe.get("hdr"),
        },
        "pacing": {
            "hook_duration_sec": hook_sec,
            "hook_verdict": "punchy" if hook_sec <= 2.2 else ("moderate" if hook_sec <= 4.0 else "slow"),
            "hard_cuts": len(hard_cuts),
            "shot_count": len(shots),
            "cuts_per_min": cuts_per_min,
            "avg_shot_sec": avg_shot,
            "median_shot_sec": med_shot,
            "min_shot_sec": round(min(shot_durs), 2) if shot_durs else 0.0,
            "max_shot_sec": round(max(shot_durs), 2) if shot_durs else 0.0,
            "flash_or_whip_accents": len(not_cuts),
            "cut_timestamps": [round(float(c["t"]), 3) for c in hard_cuts],
            "not_cuts": not_cuts,
        },
        "look": look,
        "mood": _classify_mood(look),
        "recommended_preset": preset_key,
        "recommended_preset_reason": preset_reason,
        "events_count": len((events_data or {}).get("events") or []) if isinstance(events_data, dict) else None,
        "warnings": [e for e in (c_err, l_err) if e],
    }


def _render_style_markdown(profile):
    agg = profile["aggregate"]
    lines = [
        "# Reference Style Profile",
        "",
        f"- **Generated:** `{profile['generated_at']}`",
        f"- **Reference Reels Analyzed:** `{len(profile['reels'])}`",
        f"- **Recommended Overlay Preset:** `{agg['recommended_preset']}` — {agg['recommended_preset_reason']}",
        f"- **Visual Mood:** {agg['mood']}",
        "",
        "## Pacing Blueprint",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Hook Duration (Shot 1) | `{agg['hook_duration_sec']}s` |",
        f"| Avg / Median Shot | `{agg['avg_shot_sec']}s` / `{agg['median_shot_sec']}s` |",
        f"| Cuts / Min | `{agg['cuts_per_min']}` |",
        f"| Target Cut Range | `{agg['target_min_cut_sec']}s – {agg['target_max_cut_sec']}s` |",
        f"| Flash / Whip Accents | `{agg['flash_or_whip_accents']}` |",
        "",
        "## Visual Look Fingerprint",
        "",
        "| Metric | Measured |",
        "| :--- | :--- |",
        f"| Luma (Brightness) | `{agg['look']['luma']}` |",
        f"| Contrast | `{agg['look']['contrast']}` |",
        f"| Saturation | `{agg['look']['saturation']}` |",
        f"| Warmth | `{agg['look']['warmth']}` |",
        f"| B&W Share | `{agg['look']['bw_share']}` |",
        "",
        "## Analyzed Reels",
        "",
    ]
    for r in profile["reels"]:
        lines.append(
            f"- **{r['filename']}** — `{r['probe']['width']}x{r['probe']['height']} @ {r['probe']['fps']}fps`, "
            f"`{r['probe']['duration_sec']}s`, hook `{r['pacing']['hook_duration_sec']}s` ({r['pacing']['hook_verdict']}), "
            f"`{r['pacing']['hard_cuts']}` hard cuts, preset `{r['recommended_preset']}`"
        )
    lines.append("")
    return "\n".join(lines)


def analyze_style_reference_folder(project_dir, explicit_input=None, include_events=False, timeout_sec=120):
    """
    Analyzes reference reel(s) from `<Project_Dir>/style_reference/` (or `--input`)
    and writes `style_profile.json` + `style_profile.md`.
    """
    videos = discover_reference_videos(project_dir, explicit_input=explicit_input)
    if not videos:
        return {
            "status": "missing_references",
            "message": f"No reference videos found. Drop .mp4/.mov files into {os.path.join(os.path.abspath(project_dir), 'style_reference')} or pass --input <video>.",
        }

    reels = []
    errors = []
    for v in videos:
        res = analyze_reference_reel(v, include_events=include_events, timeout_sec=timeout_sec)
        if res.get("status") == "ok":
            reels.append(res)
        else:
            errors.append(res)

    if not reels:
        return {"status": "error", "message": "All reference analyses failed.", "errors": errors}

    def _avg(vals, digits=2):
        clean = [float(x) for x in vals if x is not None]
        return round(statistics.mean(clean), digits) if clean else None

    avg_look = {
        "luma": _avg([r["look"]["luma"] for r in reels], 1),
        "contrast": _avg([r["look"]["contrast"] for r in reels], 1),
        "saturation": _avg([r["look"]["saturation"] for r in reels], 3),
        "bw_share": _avg([r["look"]["bw_share"] for r in reels], 3),
        "warmth": _avg([r["look"]["warmth"] for r in reels], 1),
    }
    avg_shot = _avg([r["pacing"]["avg_shot_sec"] for r in reels], 2) or 2.5
    med_shot = _avg([r["pacing"]["median_shot_sec"] for r in reels], 2) or 2.0
    preset_key, preset_reason = _recommend_preset(avg_look)

    profile = {
        "schema": "herotake_style_profile_v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "project_dir": os.path.abspath(project_dir),
        "aggregate": {
            "hook_duration_sec": _avg([r["pacing"]["hook_duration_sec"] for r in reels], 2),
            "avg_shot_sec": avg_shot,
            "median_shot_sec": med_shot,
            "cuts_per_min": _avg([r["pacing"]["cuts_per_min"] for r in reels], 1),
            "flash_or_whip_accents": sum(r["pacing"]["flash_or_whip_accents"] for r in reels),
            "target_min_cut_sec": round(max(0.8, min(1.8, med_shot * 0.65)), 2),
            "target_max_cut_sec": round(max(1.8, min(4.5, max(med_shot, avg_shot) * 1.15)), 2),
            "look": avg_look,
            "mood": _classify_mood(avg_look),
            "recommended_preset": preset_key,
            "recommended_preset_reason": preset_reason,
        },
        "reels": reels,
        "errors": errors,
    }

    style_dir = os.path.join(os.path.abspath(project_dir), "style_reference")
    out_dir = style_dir if os.path.isdir(style_dir) else os.path.abspath(project_dir)
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "style_profile.json")
    md_path = os.path.join(out_dir, "style_profile.md")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(profile, jf, indent=2)
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write(_render_style_markdown(profile))

    profile["json_path"] = json_path
    profile["md_path"] = md_path
    profile["status"] = "ok"
    return profile


def load_style_profile(project_dir, channel=None):
    """
    Loads the closest `style_profile.json` for a project or its parent channel:
      1. <Project_Dir>/style_reference/style_profile.json
      2. <Project_Dir>/_STYLE_REFERENCES/style_profile.json
      3. <Project_Dir>/style_profile.json
      4. <Project_Dir>/../_STYLE_REFERENCES/style_profile.json
      5. ~/Videos/<Channel Folder>/_STYLE_REFERENCES/style_profile.json
    Returns `(summary_dict, path)` or `(None, None)`.
    """
    candidates = []
    if project_dir:
        base = os.path.abspath(project_dir)
        candidates.extend([
            os.path.join(base, "style_reference", "style_profile.json"),
            os.path.join(base, "_STYLE_REFERENCES", "style_profile.json"),
            os.path.join(base, "style_profile.json"),
            os.path.join(os.path.dirname(base), "_STYLE_REFERENCES", "style_profile.json"),
        ])
    ch = str(channel or "").strip().lower()
    if not ch and project_dir:
        low = str(project_dir).lower()
        if "chop" in low:
            ch = "chopchop"
        elif "disha" in low:
            ch = "disha"
    if ch == "chopchop":
        candidates.append(str(Path.home() / "Videos" / "Chop Chop Ready" / "_STYLE_REFERENCES" / "style_profile.json"))
    elif ch == "disha":
        candidates.append(str(Path.home() / "Videos" / "Disha Mil Hi Gayi" / "_STYLE_REFERENCES" / "style_profile.json"))

    for cand in candidates:
        if not cand or not os.path.isfile(cand):
            continue
        try:
            with open(cand, "r", encoding="utf-8") as f:
                data = json.load(f)
            agg = data.get("aggregate") or {}
            if not agg:
                continue
            summary = {
                "source_path": os.path.abspath(cand),
                "recommended_preset": agg.get("recommended_preset"),
                "mood": agg.get("mood"),
                "hook_duration_sec": agg.get("hook_duration_sec"),
                "avg_shot_sec": agg.get("avg_shot_sec"),
                "cuts_per_min": agg.get("cuts_per_min"),
                "target_min_cut_sec": agg.get("target_min_cut_sec"),
                "target_max_cut_sec": agg.get("target_max_cut_sec"),
            }
            return summary, os.path.abspath(cand)
        except Exception:
            continue
    return None, None
