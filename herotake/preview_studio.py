"""
Unified Live Preview & Instant Render Studio ("No-Timeline" Mode)
-----------------------------------------------------------------
Provides a single 9:16 live preview player with instant toggles:
  - Overlay Preset (11 presets from OVERLAY_SELECTOR_PRESETS)
  - Font Pairing (Editorial Serif Italic vs Bold Sans)
  - Sound Effects (on/off), Kinetic Captions (on/off), Background Music (on/off)
  - One-click headless FFmpeg render to 720x1280 @ 60fps MP4
"""

import glob
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import webbrowser
from urllib.parse import urlparse

from .kinetic_captions import generate_kinetic_ass_captions
from .overlay_engine import OVERLAY_SELECTOR_PRESETS


def _find_first(project_dir, patterns):
    for pat in patterns:
        matches = sorted(glob.glob(os.path.join(project_dir, pat)))
        if matches:
            return matches[0]
    return None


def discover_project_media(project_dir):
    """Discovers video, voiceover, BGM, and Foley/SFX assets inside project_dir."""
    project_dir = os.path.abspath(project_dir)
    video = _find_first(project_dir, [
        "previews/full_preview_reel.mp4",
        "previews/cut_01.mp4",
        "previews/*.mp4",
        "raw_clips/*.mp4",
    ])
    vo = _find_first(project_dir, [
        "vo_editing/VO_conformed_master.wav",
        "voiceover.wav",
        "vo.wav",
        "vo_editing/*.wav",
    ])
    bgm = _find_first(project_dir, [
        "background_music.mp3",
        "background_music.wav",
    ])
    sfx_list = sorted(glob.glob(os.path.join(project_dir, "sfx_*.wav")))
    return {
        "project_dir": project_dir,
        "video": video,
        "vo": vo,
        "bgm": bgm,
        "sfx": sfx_list,
    }


def _load_timeline_cfg(project_dir):
    """Loads cut/caption data from selected_segments.json or directorial_plan.json."""
    for fname in ("selected_segments.json", "directorial_plan.json", "narrative_script.json"):
        fpath = os.path.join(project_dir, fname)
        if os.path.isfile(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and "cuts" in data:
                    return data
                if isinstance(data, list):
                    return {"cuts": data}
            except Exception:
                pass
    return {
        "cuts": [
            {"id": 1, "duration": 3.0, "vo_line": "Instant 9:16 preview ready."},
        ]
    }


def render_instant_preview(
    project_dir,
    preset_key="everyday_gold",
    font_mode="editorial",
    include_sfx=True,
    include_captions=True,
    include_bgm=True,
    output_name="instant_preview_render.mp4",
):
    """
    Headless FFmpeg render at 720x1280 @ 60fps combining video, optional kinetic .ass
    captions, voiceover, BGM, and Foley SFX into <Project_Dir>/Deliveries/<output_name>.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return {"status": "error", "message": "FFmpeg not found on PATH."}

    media = discover_project_media(project_dir)
    if not media["video"]:
        return {"status": "error", "message": f"No video clips found in {project_dir}"}

    deliveries_dir = os.path.join(media["project_dir"], "Deliveries")
    os.makedirs(deliveries_dir, exist_ok=True)
    out_mp4 = os.path.join(deliveries_dir, output_name)

    ass_path = os.path.join(deliveries_dir, "instant_captions.ass")
    if include_captions:
        cfg = _load_timeline_cfg(media["project_dir"])
        from .transcriber import load_transcript_words
        stt_words, _ = load_transcript_words(media["project_dir"])
        generate_kinetic_ass_captions(
            cfg,
            ass_path,
            fps=60.0,
            overlay_preset=preset_key,
            width=720,
            height=1280,
            word_timestamps=stt_words or None,
        )

    cmd = [ffmpeg_bin, "-y", "-i", media["video"]]
    audio_inputs = []
    if media["vo"]:
        cmd.extend(["-i", media["vo"]])
        audio_inputs.append((len(audio_inputs) + 1, 1.0))
    if include_bgm and media["bgm"]:
        cmd.extend(["-i", media["bgm"]])
        audio_inputs.append((len(audio_inputs) + 1, 0.22))
    if include_sfx and media["sfx"]:
        cmd.extend(["-i", media["sfx"][0]])
        audio_inputs.append((len(audio_inputs) + 1, 0.65))

    vf_parts = [
        "scale=720:1280:force_original_aspect_ratio=decrease",
        "pad=720:1280:(ow-iw)/2:(oh-ih)/2:black",
        "fps=60",
    ]
    if include_captions and os.path.isfile(ass_path):
        escaped_ass = ass_path.replace("\\", "/").replace(":", "\\:")
        vf_parts.append(f"ass='{escaped_ass}'")
    vf_chain = ",".join(vf_parts)

    filter_complex = [f"[0:v]{vf_chain}[vout]"]
    map_args = ["-map", "[vout]"]

    if len(audio_inputs) == 1:
        idx, vol = audio_inputs[0]
        filter_complex.append(f"[{idx}:a]volume={vol}[aout]")
        map_args.extend(["-map", "[aout]"])
    elif len(audio_inputs) > 1:
        labels = []
        for idx, vol in audio_inputs:
            lbl = f"a{idx}"
            filter_complex.append(f"[{idx}:a]volume={vol}[{lbl}]")
            labels.append(f"[{lbl}]")
        filter_complex.append(f"{''.join(labels)}amix=inputs={len(audio_inputs)}:duration=first[aout]")
        map_args.extend(["-map", "[aout]"])
    else:
        map_args.extend(["-map", "0:a?"])

    cmd.extend([
        "-filter_complex", ";".join(filter_complex),
        *map_args,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        out_mp4,
    ])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not os.path.isfile(out_mp4):
        return {
            "status": "error",
            "message": "FFmpeg render failed.",
            "stderr": (proc.stderr or "")[-1200:],
        }

    return {
        "status": "ok",
        "output_video": out_mp4,
        "preset": preset_key,
        "font_mode": font_mode,
        "include_sfx": bool(include_sfx),
        "include_captions": bool(include_captions),
        "include_bgm": bool(include_bgm),
    }


def generate_preview_studio_html(project_dir, default_preset="everyday_gold"):
    """Generates <Project_Dir>/preview_studio.html with live 9:16 preview & toggles."""
    media = discover_project_media(project_dir)
    presets_json = json.dumps(OVERLAY_SELECTOR_PRESETS)
    video_rel = os.path.relpath(media["video"], media["project_dir"]).replace("\\", "/") if media["video"] else ""
    vo_rel = os.path.relpath(media["vo"], media["project_dir"]).replace("\\", "/") if media["vo"] else ""

    html_out = os.path.join(media["project_dir"], "preview_studio.html")
    content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HeroTake Instant Preview Studio</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{
    margin: 0;
    min-height: 100vh;
    background: #0b0e17;
    color: #eef2ff;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }}
  .layout {{
    display: grid;
    grid-template-columns: 360px 360px;
    gap: 28px;
    align-items: start;
  }}
  .panel {{
    background: #141926;
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 20px;
    padding: 22px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}
  h1 {{ font-size: 18px; margin: 0; }}
  .muted {{ font-size: 12px; color: #94a3b8; }}
  .seg-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  button, select {{
    background: #1e2638;
    color: #eef2ff;
    border: 1px solid rgba(255,255,255,0.14);
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 14px;
    cursor: pointer;
  }}
  button.active {{ border-color: #3b82f6; background: #1d3557; }}
  .toggle {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 14px;
  }}
  .render-btn {{
    background: #2563eb;
    border-color: #3b82f6;
    font-weight: 700;
    padding: 13px;
  }}
  .phone {{
    position: relative;
    width: 360px;
    height: 640px;
    background: #000;
    border-radius: 24px;
    overflow: hidden;
    border: 2px solid rgba(255,255,255,0.14);
  }}
  video {{ width: 100%; height: 100%; object-fit: cover; }}
  .live-overlay {{
    position: absolute;
    left: 20px;
    right: 20px;
    bottom: 96px;
    text-align: center;
    pointer-events: none;
  }}
  .ov-line1 {{ font-size: 32px; line-height: 0.9; font-style: italic; font-family: Georgia, serif; }}
  .ov-line2 {{ font-size: 28px; font-weight: 900; margin-top: -4px; }}
  .status {{ font-size: 12px; color: #34d399; min-height: 18px; word-break: break-all; }}
</style>
</head>
<body>
  <div class="layout">
    <div class="panel">
      <div>
        <h1>HeroTake Preview Settings</h1>
        <div class="muted">720x1280 @ 60fps &middot; Instant Toggle &amp; Render</div>
      </div>
      <label class="muted">Overlay Preset
        <select id="presetSelect" style="width:100%;margin-top:6px;"></select>
      </label>
      <div>
        <div class="muted" style="margin-bottom:6px;">Font Pairing</div>
        <div class="seg-row">
          <button id="fontEditorial" class="active" onclick="setFont('editorial')">Serif + Sans</button>
          <button id="fontSans" onclick="setFont('sans')">Bold Sans</button>
        </div>
      </div>
      <label class="toggle"><span>Sound Effects (Foley)</span><input type="checkbox" id="chkSfx" checked /></label>
      <label class="toggle"><span>Kinetic Captions (.ass)</span><input type="checkbox" id="chkCap" checked onchange="syncOverlay()" /></label>
      <label class="toggle"><span>Background Music</span><input type="checkbox" id="chkBgm" checked /></label>
      <button class="render-btn" onclick="triggerRender()">Render 720x1280 MP4</button>
      <div class="status" id="statusMsg"></div>
    </div>

    <div class="phone">
      <video id="vid" src="{video_rel}" controls playsinline loop></video>
      <audio id="voAudio" src="{vo_rel}"></audio>
      <div class="live-overlay" id="liveOverlay">
        <div class="ov-line1" id="ov1">Something</div>
        <div class="ov-line2" id="ov2">for everyday</div>
      </div>
    </div>
  </div>
<script>
  const PRESETS = {presets_json};
  let fontMode = 'editorial';
  const sel = document.getElementById('presetSelect');
  Object.entries(PRESETS).forEach(([k, v]) => {{
    const opt = document.createElement('option');
    opt.value = k; opt.textContent = v.name || k;
    if (k === '{default_preset}') opt.selected = true;
    sel.appendChild(opt);
  }});
  sel.onchange = syncOverlay;

  function setFont(mode) {{
    fontMode = mode;
    document.getElementById('fontEditorial').classList.toggle('active', mode === 'editorial');
    document.getElementById('fontSans').classList.toggle('active', mode === 'sans');
    syncOverlay();
  }}

  function syncOverlay() {{
    const p = PRESETS[sel.value] || PRESETS.everyday_gold;
    const ov = document.getElementById('liveOverlay');
    const l1 = document.getElementById('ov1');
    const l2 = document.getElementById('ov2');
    ov.style.display = document.getElementById('chkCap').checked ? 'block' : 'none';
    l1.style.color = p.line1_color;
    l2.style.color = p.line2_color;
    l1.style.fontFamily = fontMode === 'sans' ? "'Inter', sans-serif" : "Georgia, serif";
    l1.style.fontStyle = fontMode === 'sans' ? "normal" : "italic";
    l1.style.textShadow = `0 0 16px ${{p.halo_color}}99, 0 6px 12px rgba(0,0,0,0.88)`;
    l2.style.textShadow = `0 0 14px ${{p.halo_color}}88, 0 6px 12px rgba(0,0,0,0.88)`;
  }}
  syncOverlay();

  async function triggerRender() {{
    const msg = document.getElementById('statusMsg');
    msg.textContent = 'Rendering 720x1280 @ 60fps MP4...';
    try {{
      const res = await fetch('/api/render', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          preset_key: sel.value,
          font_mode: fontMode,
          include_sfx: document.getElementById('chkSfx').checked,
          include_captions: document.getElementById('chkCap').checked,
          include_bgm: document.getElementById('chkBgm').checked,
        }})
      }});
      const data = await res.json();
      msg.textContent = data.status === 'ok' ? 'Rendered: ' + data.output_video : ('Error: ' + (data.message || 'failed'));
    }} catch (e) {{
      msg.textContent = 'Run `herotake preview --dir <DIR>` to enable one-click render.';
    }}
  }}
</script>
</body>
</html>
"""
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(content)
    return html_out


def serve_preview_studio(project_dir, port=0, open_browser=True):
    """Starts a local HTTP server for preview_studio.html with POST /api/render."""
    project_dir = os.path.abspath(project_dir)
    generate_preview_studio_html(project_dir)

    class StudioHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=project_dir, **kwargs)

        def do_POST(self):
            if urlparse(self.path).path != "/api/render":
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            result = render_instant_preview(
                project_dir,
                preset_key=payload.get("preset_key", "everyday_gold"),
                font_mode=payload.get("font_mode", "editorial"),
                include_sfx=payload.get("include_sfx", True),
                include_captions=payload.get("include_captions", True),
                include_bgm=payload.get("include_bgm", True),
            )
            body = json.dumps(result).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with socketserver.TCPServer(("127.0.0.1", port), StudioHandler) as httpd:
        actual_port = httpd.server_address[1]
        url = f"http://127.0.0.1:{actual_port}/preview_studio.html"
        print(f"\n🎬 HeroTake Live Preview Studio running at: {url}")
        print("   Press Ctrl+C to stop.\n")
        if open_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
