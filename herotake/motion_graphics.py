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
    fps=60,
    execute=True,
):
    """
    Writes <Project_Dir>/overlays/<stem>.html and renders it via HyperFrames CLI
    into <Project_Dir>/previews/<output_name> (720x1280 @ 60fps default).
    """
    project_dir = os.path.abspath(project_dir)
    overlays_dir = os.path.join(project_dir, "overlays")
    previews_dir = os.path.join(project_dir, "previews")
    os.makedirs(overlays_dir, exist_ok=True)
    os.makedirs(previews_dir, exist_ok=True)

    stem = os.path.splitext(os.path.basename(output_name))[0]
    html_path = os.path.join(overlays_dir, f"{stem}.html")
    ext = ".webm" if transparent else ".mp4"
    out_path = os.path.join(previews_dir, f"{stem}{ext}")

    html_content = build_motion_html(
        template=template,
        title=title,
        subtitle=subtitle,
        badge=badge,
        items=items,
        duration_sec=duration_sec,
        preset_key=preset_key,
        font_mode=font_mode,
        transparent=transparent,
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
        "--output",
        out_path,
    ]
    if transparent:
        cmd.extend(["--format", "webm"])

    if not execute or not readiness["ready"]:
        return {
            "status": "needs_setup" if not readiness["ready"] else "dry_run",
            "html_path": html_path,
            "planned_output": out_path,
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
            "returncode": proc.returncode,
            "stderr": (proc.stderr or proc.stdout or "")[-1200:],
        }

    return {
        "status": "ok",
        "html_path": html_path,
        "output_video": out_path,
        "fps": int(fps),
        "preset": preset_key,
        "template": template,
    }


def generate_channel_motion_pack(
    project_dir,
    channel="disha",
    project_title="Episode",
    preset_key=None,
    execute=False,
):
    """
    Phase 1B helper: auto-generates channel-matched HyperFrames motion-graphic
    HTML compositions into <Project_Dir>/overlays/ (instantaneous when execute=False).
    """
    ch = str(channel or "disha").lower()
    if ch == "chopchop":
        active_preset = preset_key or "chili_bistro"
        specs = [
            ("step_card", "Step One", project_title, "STEP 1 / 4", ["Prep", "Sear", "Plate"], "motion_step_card.mp4"),
            ("replaces_card", "Light & Crisp", "Zero Excess Oil", "REPLACES", ["Deep Frying", "Heavy Cream"], "motion_replaces.mp4"),
        ]
    else:
        active_preset = preset_key or "road_trip"
        specs = [
            ("hud_progress", project_title, "Journey Progress", "DISHA MIL HI GAYI", None, "motion_hud_progress.mp4"),
            ("step_card", project_title, "Route & Highlights", "STOP 1 / 4", ["Scenic", "Workation", "Local Food"], "motion_step_card.mp4"),
        ]

    results = []
    for tpl, title, sub, badge, items, out_name in specs:
        results.append(
            generate_motion_graphic(
                project_dir,
                template=tpl,
                title=title,
                subtitle=sub,
                badge=badge,
                items=items,
                preset_key=active_preset,
                output_name=out_name,
                transparent=(tpl == "hud_progress"),
                execute=execute,
            )
        )
    return {"channel": ch, "preset": active_preset, "assets": results}
