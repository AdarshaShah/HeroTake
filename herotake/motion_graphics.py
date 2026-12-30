"""
Programmatic Motion Graphics Engine (HyperFrames Bridge)
--------------------------------------------------------
Generates 720x1280 @ 60fps HTML/CSS/JS motion-graphics compositions styled with
HeroTake's Overlay Selector Presets and renders them to MP4 / transparent WebM
via `npx.cmd hyperframes render` (with HYPERFRAMES_NO_TELEMETRY=1).
"""

import html
import json
import os
import shutil
import subprocess
import time
from .overlay_engine import OVERLAY_SELECTOR_PRESETS


SUPPORTED_TEMPLATES = ("step_card", "replaces_card", "split_header", "hud_progress")


def _get_npx_cmd():
    """Returns the executable path for npx.cmd / npx on Windows or POSIX."""
    return shutil.which("npx.cmd") or shutil.which("npx")


def check_hyperframes_readiness():
    """Checks whether Node.js, npx(.cmd), and FFmpeg are available for HyperFrames."""
    npx_bin = _get_npx_cmd()
    ffmpeg_bin = shutil.which("ffmpeg")
    return {
        "ready": bool(npx_bin and ffmpeg_bin),
        "npx": npx_bin,
        "ffmpeg": ffmpeg_bin,
    }


def _preset_style(preset_key="everyday_gold", font_mode="editorial"):
    preset = OVERLAY_SELECTOR_PRESETS.get(
        str(preset_key or "everyday_gold").lower(),
        OVERLAY_SELECTOR_PRESETS["everyday_gold"],
    )
    if str(font_mode).lower() == "sans":
        line1_font = "'Montserrat', 'Inter', 'Segoe UI', sans-serif"
        line1_style = "normal"
        line1_weight = "800"
    else:
        line1_font = "'Playfair Display', 'Georgia', serif"
        line1_style = "italic"
        line1_weight = "700"
    return {
        "preset": preset,
        "line1_font": line1_font,
        "line1_style": line1_style,
        "line1_weight": line1_weight,
        "line2_font": "'Montserrat', 'Inter', 'Segoe UI', sans-serif",
    }


def build_motion_html(
    template="step_card",
    title="Step One",
    subtitle="Zero Manual Timeline",
    badge="STEP 1 / 4",
    items=None,
    duration_sec=3.0,
    preset_key="everyday_gold",
    font_mode="editorial",
    width=720,
    height=1280,
    transparent=False,
):
    """
    Builds a self-contained HyperFrames-compatible HTML5/CSS3 composition
    at 720x1280 (9:16 vertical) using the active HeroTake Overlay Preset.
    """
    tpl = template if template in SUPPORTED_TEMPLATES else "step_card"
    st = _preset_style(preset_key, font_mode)
    p = st["preset"]
    c1 = p.get("line1_color", "#FFFFFF")
    c2 = p.get("line2_color", "#F9D807")
    halo = p.get("halo_color", "#FFFFFF")
    bg_css = "transparent" if transparent else "#06080f"

    esc_title = html.escape(str(title or ""))
    esc_sub = html.escape(str(subtitle or ""))
    esc_badge = html.escape(str(badge or ""))
    items_list = [html.escape(str(x)) for x in (items or ["FFmpeg Cuts", "Whisper Captions", "HyperFrames 3D"])]

    if tpl == "replaces_card":
        chips_html = "".join(
            f'<div class="strike-chip" style="animation-delay:{0.15 + i * 0.12:.2f}s">{item}</div>'
            for i, item in enumerate(items_list[:4])
        )
        body_markup = f"""
        <div class="stage">
          <div class="pill">{esc_badge or 'REPLACES'}</div>
          <div class="chips-row">{chips_html}</div>
          <div class="hero-card pop-in">
            <div class="line1">{esc_title}</div>
            <div class="line2">{esc_sub}</div>
          </div>
        </div>"""
    elif tpl == "split_header":
        body_markup = f"""
        <div class="split-top">
          <div class="pill">{esc_badge}</div>
          <div class="hero-card pop-in">
            <div class="line1">{esc_title}</div>
            <div class="line2">{esc_sub}</div>
          </div>
        </div>"""
    elif tpl == "hud_progress":
        segs = "".join('<div class="seg"><span></span></div>' for _ in range(4))
        body_markup = f"""
        <div class="hud-top">
          <div class="hud-brand">{esc_badge or 'HEROTAKE'}</div>
          <div class="hud-segs">{segs}</div>
          <div class="hud-tag">{esc_title}</div>
        </div>
        <div class="hud-bottom">
          <div class="pulse-ring"></div>
          <div class="hud-sub">{esc_sub}</div>
        </div>"""
    else:  # step_card
        cards_html = "".join(
            f'<div class="mini-card" style="animation-delay:{0.25 + i * 0.10:.2f}s">{item}</div>'
            for i, item in enumerate(items_list[:3])
        )
        body_markup = f"""
        <div class="stage">
          <div class="pill pop-in">{esc_badge}</div>
          <div class="hero-card pop-in">
            <div class="line1">{esc_title}</div>
            <div class="line2">{esc_sub}</div>
          </div>
          <div class="mini-grid">{cards_html}</div>
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en" data-duration="{float(duration_sec):.2f}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width={width}, height={height}, initial-scale=1.0" />
<title>HeroTake Motion - {tpl}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: {bg_css};
    font-family: {st['line2_font']};
    color: {c1};
  }}
  .stage {{
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 48px 36px;
    gap: 24px;
    background: {"transparent" if transparent else "radial-gradient(circle at 50% 35%, rgba(255,255,255,0.08), transparent 65%)"};
  }}
  .split-top {{
    width: 100%;
    height: 50%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 36px;
    gap: 18px;
    background: {"transparent" if transparent else "#06080f"};
    border-bottom: 2px solid rgba(255,255,255,0.14);
  }}
  .pill {{
    padding: 10px 22px;
    border-radius: 999px;
    background: rgba(255,255,255,0.10);
    border: 1px solid rgba(255,255,255,0.22);
    font-size: 20px;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: {c2};
  }}
  .hero-card {{
    text-align: center;
    padding: 28px 24px;
    border-radius: 24px;
    background: rgba(15, 20, 34, 0.78);
    border: 1px solid rgba(255,255,255,0.14);
    box-shadow: 0 24px 60px rgba(0,0,0,0.55);
  }}
  .line1 {{
    font-family: {st['line1_font']};
    font-style: {st['line1_style']};
    font-weight: {st['line1_weight']};
    font-size: 62px;
    line-height: 0.92;
    color: {c1};
    text-shadow: 0 0 18px {halo}88, 0 8px 14px rgba(0,0,0,0.88);
  }}
  .line2 {{
    margin-top: -8px;
    font-family: {st['line2_font']};
    font-weight: 900;
    font-size: 46px;
    line-height: 1.05;
    color: {c2};
    text-shadow: 0 0 16px {halo}66, 0 8px 14px rgba(0,0,0,0.88);
  }}
  .mini-grid, .chips-row {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 12px;
  }}
  .mini-card {{
    padding: 14px 20px;
    border-radius: 16px;
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.18);
    font-size: 22px;
    font-weight: 700;
    opacity: 0;
    animation: springPop 0.55s cubic-bezier(0.22, 1.35, 0.36, 1) forwards;
  }}
  .strike-chip {{
    position: relative;
    padding: 12px 18px;
    border-radius: 12px;
    background: rgba(255,255,255,0.07);
    font-size: 24px;
    font-weight: 700;
    opacity: 0;
    animation: springPop 0.45s ease-out forwards;
  }}
  .strike-chip::after {{
    content: "";
    position: absolute;
    left: 6%;
    right: 6%;
    top: 50%;
    height: 4px;
    background: #ff3b30;
    transform: rotate(-6deg);
  }}
  .hud-top {{
    position: absolute;
    top: 44px;
    left: 28px;
    right: 28px;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 16px;
    border-radius: 16px;
    background: rgba(10,14,24,0.82);
    border: 1px solid rgba(255,255,255,0.16);
  }}
  .hud-brand {{ font-weight: 800; font-size: 18px; color: {c1}; }}
  .hud-segs {{ flex: 1; display: flex; gap: 6px; }}
  .seg {{ flex: 1; height: 6px; border-radius: 99px; background: rgba(255,255,255,0.2); overflow: hidden; }}
  .seg span {{ display: block; height: 100%; width: 100%; background: {c2}; animation: fillBar {float(duration_sec):.2f}s linear forwards; }}
  .hud-tag {{ font-size: 16px; font-weight: 800; color: {c2}; }}
  .hud-bottom {{
    position: absolute;
    bottom: 64px;
    left: 0;
    right: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }}
  .pulse-ring {{
    width: 58px;
    height: 58px;
    border-radius: 50%;
    border: 4px solid {c2};
    animation: pulse 1.1s ease-in-out infinite;
  }}
  .hud-sub {{ font-size: 20px; font-weight: 700; color: {c1}; }}
  .pop-in {{
    opacity: 0;
    animation: springPop 0.6s cubic-bezier(0.22, 1.35, 0.36, 1) forwards;
  }}
  @keyframes springPop {{
    0% {{ opacity: 0; transform: translateY(24px) scale(0.88); }}
    100% {{ opacity: 1; transform: translateY(0) scale(1); }}
  }}
  @keyframes fillBar {{
    0% {{ transform: translateX(-100%); }}
    100% {{ transform: translateX(0); }}
  }}
  @keyframes pulse {{
    0%, 100% {{ transform: scale(1); opacity: 0.9; }}
    50% {{ transform: scale(1.16); opacity: 0.45; }}
  }}
</style>
</head>
<body>
  {body_markup}
</body>
</html>
"""


def generate_motion_graphic(
    project_dir,
    template="step_card",
    title="Step One",
    subtitle="Zero Manual Timeline",
    badge="STEP 1 / 4",
    items=None,
    duration_sec=3.0,
    preset_key="everyday_gold",
    font_mode="editorial",
    output_name="motion_card.mp4",
    transparent=False,
    output_format=None,
    output_dir=None,
    fps=60,
    quality="looks",
    execute=True,
):
    """
    Writes <Project_Dir>/overlays/<stem>.html and renders it via HyperFrames CLI
    into <output_dir> (default: <Project_Dir>/previews/) at 720x1280 @ 60fps.
    Supports `output_format` in {"mp4", "webm", "mov"} — use "mov" (ProRes 4444
    with alpha) for native DaVinci Resolve Studio Track V3 playback on Intel Iris Xe.
    """
    project_dir = os.path.abspath(project_dir)
    overlays_dir = os.path.join(project_dir, "overlays")
    target_out_dir = os.path.abspath(output_dir) if output_dir else os.path.join(project_dir, "previews")
    os.makedirs(overlays_dir, exist_ok=True)
    os.makedirs(target_out_dir, exist_ok=True)

    stem = os.path.splitext(os.path.basename(output_name))[0]
    html_path = os.path.join(overlays_dir, f"{stem}.html")
    fmt = str(output_format or ("webm" if transparent else "mp4")).strip().lower().lstrip(".")
    if fmt not in ("mp4", "webm", "mov"):
        fmt = "mov" if transparent else "mp4"
    use_alpha = bool(transparent or fmt in ("webm", "mov"))
    out_path = os.path.join(target_out_dir, f"{stem}.{fmt}")

    html_content = build_motion_html(
        template=template,
        title=title,
        subtitle=subtitle,
        badge=badge,
        items=items,
        duration_sec=duration_sec,
        preset_key=preset_key,
        font_mode=font_mode,
        transparent=use_alpha,
    )
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    readiness = check_hyperframes_readiness()
    cmd = [
        readiness["npx"] or "npx.cmd",
        "--yes",
        "hyperframes",
        "render",
        "-c",
        html_path,
        "--fps",
        str(int(fps)),
        "--quality",
        str(quality),
        "--output",
        out_path,
    ]
    if fmt in ("webm", "mov"):
        cmd.extend(["--format", fmt])

    if not execute or not readiness["ready"]:
        return {
            "status": "needs_setup" if not readiness["ready"] else "dry_run",
            "html_path": html_path,
            "planned_output": out_path,
            "format": fmt,
            "transparent": use_alpha,
            "duration_sec": float(duration_sec),
            "fps": int(fps),
            "preset": preset_key,
            "template": template,
            "readiness": readiness,
            "command": cmd,
        }

    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    proc = subprocess.run(cmd, cwd=project_dir, env=env, capture_output=True, text=True)
    if proc.returncode != 0 or not os.path.isfile(out_path):
        return {
            "status": "render_error",
            "html_path": html_path,
            "planned_output": out_path,
            "format": fmt,
            "returncode": proc.returncode,
            "stderr": (proc.stderr or proc.stdout or "")[-1200:],
        }

    return {
        "status": "ok",
        "html_path": html_path,
        "output_video": out_path,
        "format": fmt,
        "transparent": use_alpha,
        "duration_sec": float(duration_sec),
        "fps": int(fps),
        "preset": preset_key,
        "template": template,
        "file_size_bytes": os.path.getsize(out_path),
    }


def generate_channel_motion_pack(
    project_dir,
    channel="disha",
    project_title="Episode",
    preset_key=None,
    output_format="mov",
    track_index=3,
    fps=60,
    execute=False,
):
    """
    Phase 1B helper: auto-generates channel-matched HyperFrames motion-graphic
    HTML compositions into <Project_Dir>/overlays/ and writes
    <Project_Dir>/overlays/motion_manifest.json for Resolve Track V3 placement.
    """
    project_dir = os.path.abspath(project_dir)
    overlays_dir = os.path.join(project_dir, "overlays")
    os.makedirs(overlays_dir, exist_ok=True)

    ch = str(channel or "disha").lower()
    if ch == "chopchop":
        active_preset = preset_key or "chili_bistro"
        specs = [
            ("step_card", "Step One", project_title, "STEP 1 / 4", ["Prep", "Sear", "Plate"], "motion_step_card", 3.0, 0),
            ("replaces_card", "Light & Crisp", "Zero Excess Oil", "REPLACES", ["Deep Frying", "Heavy Cream"], "motion_replaces", 3.0, int(fps * 4)),
        ]
    else:
        active_preset = preset_key or "road_trip"
        specs = [
            ("hud_progress", project_title, "Journey Progress", "DISHA MIL HI GAYI", None, "motion_hud_progress", 4.0, 0),
            ("step_card", project_title, "Route & Highlights", "STOP 1 / 4", ["Scenic", "Workation", "Local Food"], "motion_step_card", 3.0, int(fps * 5)),
        ]

    results = []
    manifest_clips = []
    for tpl, title, sub, badge, items, stem, dur_sec, rec_frame in specs:
        res = generate_motion_graphic(
            project_dir,
            template=tpl,
            title=title,
            subtitle=sub,
            badge=badge,
            items=items,
            duration_sec=dur_sec,
            preset_key=active_preset,
            output_name=f"{stem}.{output_format}",
            transparent=True,
            output_format=output_format,
            output_dir=overlays_dir,
            fps=fps,
            execute=execute,
        )
        results.append(res)
        out_file = res.get("output_video") or res.get("planned_output")
        manifest_clips.append({
            "name": stem,
            "template": tpl,
            "html_path": res["html_path"],
            "output_path": out_file,
            "format": res.get("format", output_format),
            "transparent": True,
            "track_index": int(track_index),
            "record_frame": int(rec_frame),
            "duration_sec": float(dur_sec),
            "fps": int(fps),
            "status": "rendered" if res.get("status") == "ok" else "staged",
            "error": res.get("stderr"),
        })

    manifest_path = os.path.join(overlays_dir, "motion_manifest.json")
    manifest = {
        "schema": "herotake_motion_manifest_v1",
        "channel": ch,
        "preset": active_preset,
        "track_index": int(track_index),
        "format": output_format,
        "fps": int(fps),
        "clips": manifest_clips,
    }
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)

    return {
        "channel": ch,
        "preset": active_preset,
        "manifest_path": manifest_path,
        "assets": results,
        "clips": manifest_clips,
    }


def render_motion_pack(
    project_dir,
    output_format="mov",
    fps=60,
    quality="looks",
    track_index=3,
    execute=True,
):
    """
    Renders all staged HTML motion compositions listed in <Project_Dir>/overlays/motion_manifest.json
    (or discovered `overlays/motion_*.html`) into transparent ProRes 4444 `.mov` / `.webm` clips
    ready for DaVinci Resolve Studio Track V3 placement.
    """
    project_dir = os.path.abspath(project_dir)
    overlays_dir = os.path.join(project_dir, "overlays")
    manifest_path = os.path.join(overlays_dir, "motion_manifest.json")

    manifest = None
    if os.path.isfile(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
        clips = manifest.get("clips", [])
    else:
        clips = []
        if os.path.isdir(overlays_dir):
            rec_cursor = 0
            for fname in sorted(os.listdir(overlays_dir)):
                if fname.startswith("motion_") and fname.endswith(".html"):
                    stem = os.path.splitext(fname)[0]
                    clips.append({
                        "name": stem,
                        "template": "custom",
                        "html_path": os.path.join(overlays_dir, fname),
                        "output_path": os.path.join(overlays_dir, f"{stem}.{output_format}"),
                        "format": output_format,
                        "transparent": True,
                        "track_index": int(track_index),
                        "record_frame": rec_cursor,
                        "duration_sec": 3.0,
                        "fps": int(fps),
                        "status": "staged",
                    })
                    rec_cursor += int(fps * 4)
        manifest = {
            "schema": "herotake_motion_manifest_v1",
            "track_index": int(track_index),
            "format": output_format,
            "fps": int(fps),
            "clips": clips,
        }

    readiness = check_hyperframes_readiness()
    fmt = str(output_format or "mov").strip().lower().lstrip(".")
    rendered_count = 0
    errors = []

    for clip in clips:
        html_path = clip.get("html_path")
        if not html_path or not os.path.isfile(html_path):
            clip["status"] = "missing_html"
            errors.append(f"Missing HTML: {html_path}")
            continue
        stem = clip.get("name") or os.path.splitext(os.path.basename(html_path))[0]
        out_path = os.path.join(overlays_dir, f"{stem}.{fmt}")
        clip["output_path"] = out_path
        clip["format"] = fmt
        clip["track_index"] = int(clip.get("track_index") or track_index)
        clip["fps"] = int(fps)

        if not execute or not readiness["ready"]:
            clip["status"] = "dry_run" if readiness["ready"] else "needs_setup"
            continue

        cmd = [
            readiness["npx"] or "npx.cmd",
            "--yes",
            "hyperframes",
            "render",
            "-c",
            html_path,
            "--fps",
            str(int(fps)),
            "--quality",
            str(quality),
            "--output",
            out_path,
        ]
        if fmt in ("webm", "mov"):
            cmd.extend(["--format", fmt])

        env = os.environ.copy()
        env["HYPERFRAMES_NO_TELEMETRY"] = "1"
        proc = subprocess.run(cmd, cwd=project_dir, env=env, capture_output=True, text=True)
        if proc.returncode == 0 and os.path.isfile(out_path):
            clip["status"] = "rendered"
            clip["file_size_bytes"] = os.path.getsize(out_path)
            clip["rendered_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            clip["error"] = None
            rendered_count += 1
        else:
            clip["status"] = "render_error"
            clip["error"] = (proc.stderr or proc.stdout or "")[-800:]
            errors.append(f"{stem}: exit {proc.returncode}")

    os.makedirs(overlays_dir, exist_ok=True)
    manifest["format"] = fmt
    manifest["fps"] = int(fps)
    manifest["track_index"] = int(track_index)
    manifest["clips"] = clips
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)

    return {
        "status": "ok" if (rendered_count > 0 or (not execute and clips)) else ("needs_setup" if not readiness["ready"] else "empty_or_error"),
        "manifest_path": manifest_path,
        "format": fmt,
        "track_index": int(track_index),
        "total_clips": len(clips),
        "rendered_count": rendered_count,
        "errors": errors,
        "clips": clips,
    }
