# 🎬 HeroTake

> **The Autonomous AI Video Directorial Suite**: Lightning-fast offline take perception, 1-shot rough cut assembly in **CutWire Drift**, and strictly gated cinema conform in **DaVinci Resolve**.

[![Release](https://img.shields.io/badge/release-v0.1-blue.svg)](https://github.com/AdarshaShah/HeroTake/releases)
[![Python](https://img.shields.io/badge/python-3.10+-brightgreen.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![NLE](https://img.shields.io/badge/NLE-CutWire%20Drift%20%7C%20DaVinci%20Resolve-orange.svg)](https://blackmagicdesign.com)

---

## 🌟 Why This Project Exists

Most "AI video editors" fall into two extremes:
1. **Black-box generators**: You upload 20GB of video to the cloud, wait 30 minutes, and receive an un-editable flat MP4 with awkward cuts and out-of-sync audio.
2. **Rigid auto-clippers**: They blindly slice videos at arbitrary timestamps or transcribe speech with sluggish cloud APIs, discarding beautiful silent B-roll and missing the creator's true voice.

**HeroTake was created to solve this.** 

HeroTake acts as an autonomous **Directorial Co-Pilot**. It runs entirely locally on your machine, scans raw camera takes in milliseconds, automatically filters out bloopers and speech restarts, preserves cinematic B-roll, and builds an interactive, editable timeline in **CutWire Drift**. 

For everyday social reels, you finish and export in Drift in seconds. For cinema master projects, a single voice command (`"move to Resolve"`) compiles a zero-gap **DaVinci Resolve FCPXML** with Fairlight audio ducking, DaVinci Wide Gamut color transforms, and 35mm film print emulation.

---

## 👥 Who Is This For?

- **Solo Creators & Vloggers**: Stop spending 4 hours scrubbing through 50 takes just to find the one where you didn't stumble over your words.
- **Couple & Travel Filmmakers**: Balance personal character banter with scenic architectural pacing using pluggable channel DNA profiles.
- **Professional Video Editors**: Offload the tedious rough-cut and take-organization phase, receiving a pristine FCPXML timeline ready for final grading in DaVinci Resolve.
- **AI Agent Engineers**: Orchestrate complete video production pipelines across Antigravity, Claude Code, and Cursor via native Model Context Protocol (MCP) servers.

---

## 🏗️ Architecture & Interaction Flow

```mermaid
flowchart TD
    User([Creator / User]) <-->|Directorial Dialogue| Director[herotake-director]
    
    subgraph S1["Stage 1: Offline Perception & Audit (Python Engine)"]
        VAD["audio_scanner (<30ms VAD & Take Classifier)"]
        KFE["keyframe_extractor (48-cell Storyboard Sheets)"]
        Profiles["Channel Profiles (profiles/channels/name.md)"]
    end
    
    subgraph S2["Stage 2: 1-Shot Timeline Assembly (CutWire Drift MCP)"]
        Drift["CutWire Drift Timeline\nTrack 0: Overlays | Track 1: Subtitles\nTrack 2: Hero Video Takes | Track 3: Music Bed"]
    end
    
    subgraph S3["Autonomous Background Subagents (invoke_subagent)"]
        Color["herotake-colorist-agent\n(DWG / Rec.2020 / Kodak 2383)"]
        Analytics["herotake-analytics-agent\n(Retention Cliffs / Calibration)"]
    end

    Director --> S1
    S1 --> S2
    Director -.->|Offloads Color| Color
    Director -.->|Offloads Analytics| Analytics
    
    Drift --> Review{Creator Review in Drift}
    Review -->|Tier 1: Fast Social Finish| Export[Direct Social Export]
    Review -.->|Tier 2: 'move to Resolve'| Gate{Explicit Resolve Command?}
    Gate -->|Yes| Resolve[DaVinci Resolve Cinema Conform Alt+A]
```

---

## ✨ Key Features

### 1. Multi-Vector Take Perception (<30ms VAD + 4 FPS Ultra Storyboards)
- **Visuals Lead ($w_{\text{visual}} \approx 0.60$)**: Evaluates facial micro-expressions, framing, motion stability, and lighting peak aesthetics at **4 FPS (250ms cadence)** to eliminate blink artifacts and capture authentic smiles and reactions.
- **Ultra 96-Cell Storyboard Sheets**: Generates high-density 96-cell contact sheets (24.0s @ 4 FPS per page on a 1920px canvas) with burned-in HUD timecodes and zero letterbox voids.
- **Zero Silence Penalty**: Pure visual B-roll, nature ambiance, and visual holding poses receive a neutral acoustic baseline (82.0) with zero penalty. Trailing silence after speech never truncates visual action.
- **B-Roll Spoken Discussion Tri-Vector Alignment**:
  - **Type 1: Production Noise & Chatter** $\to$ Mute Track A2 (-99dB). Studio VO & Music drive cleanly.
  - **Type 2: Environmental / Diegetic Dialogue** $\to$ Dip Track A2 to -15dB under VO for atmospheric realism.
  - **Type 3: Candid Banter & Organic Reactions (L-Cut Gold)** $\to$ Spotlight Track A2 at 0dB, pausing studio VO so raw couple chemistry is featured unobstructed.

### 2. The 1-Shot CutWire Drift Assembly (5-Track Architecture)
- Builds a complete timeline directly in **CutWire Drift** via stdio MCP in a single atomic turn across 5 dedicated tracks:
  - **Track 0**: Branded Kinetic Overlays (Two-tier 3D / Procedural)
  - **Track 1**: Dialog Subtitles
  - **Track 2**: Stabilized Video Takes (two-pass keyframe smoothing 25, `tripod: false`)
  - **Track 3**: Voiceover / Narrative Spine (with automatic `voiceover.mp3` or `vo.wav` discovery)
  - **Track 4**: Background Music Bed (ducked dynamically under speech)
- Implements `set_loop_work_area: true` and automatically saves `<Project_Name>.drift` bundles in the project directory.

### 3. The Strict DaVinci Resolve & Remotion Gate
- DaVinci Resolve FCPXML (`project_timeline.fcpxml`), EDL markers (`project_markers.edl`), and deterministic Remotion specs (`remotion_timeline.json`) are compiled **strictly and only upon explicit creator command** (`"move to Resolve"`).
- **Strict 3-Track Sound Hierarchy**:
  - **Track A1**: Voiceover Narrative Spine (`lane="-1"`)
  - **Track A2**: Ambient Foley & Live Reaction (`lane="-2"`, with Type 3 Candid L-Cuts at 0dB and Type 2 Foley at -15dB)
  - **Track A3**: Background Music Bed (`lane="-3"`)
- **Resilient Fallback**: Conforming queries live Drift MCP stdio, automatically falling back to local `.drift` bundles or `directorial_plan.json` if Drift is closed.

### 4. Pluggable Channel Brand Profiles
- Store your channel's narrative rules, host archetypes, vocal rhythm, and visual aesthetics in modular Markdown profiles (`profiles/channels/`):
  - `disha.md`: Corporate couple travel dynamics, highway snack audit, and vulnerable storytelling.
  - `chopchop.md`: High-efficiency single-pot culinary pacing and sensory sound cues.
  - `template.md`: Universal starter template for any new creator.

### 5. Frictionless YouTube Analytics
- **Zero-Config Offline Mode (Default)**: Drag and drop your YouTube Studio retention CSV (`Table data.csv`) into the folder. `herotake-analytics-agent` crunches drop-off cliffs instantly offline with zero cloud credentials.
- **Optional Live Sync**: Follow the 3-step guide in `docs/youtube_setup.md` to enable automated YouTube Data & Reporting API queries.

---

## ⚡ Quickstart

### 1. Clone & Install
```bash
git clone https://github.com/AdarshaShah/HeroTake.git
cd HeroTake
pip install -e .
```

### 2. Verify Your Environment
Run the built-in system doctor:
```bash
herotake doctor
```
If FFmpeg is missing, install it with one command:
- **Windows**: `winget install Gyan.FFmpeg`
- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt install ffmpeg`

### 3. Deploy Skills & Subagents
Automatically register HeroTake into Antigravity, Claude Code, or Cursor:
```bash
herotake install
```

### 4. Run the 5-Second Smoke Test
Verify keyframing, acoustic scanning, and pipeline integrity:
```bash
herotake demo
```

---

## 💬 Usage with AI Assistants

In Antigravity, Claude Code, or Cursor, simply invoke the Director:
```text
/herotake-director
```

### Directorial Commands:
- *"Inspect the camera takes in my current folder."*
- *"Assemble a vertical rough cut in CutWire Drift using the disha channel profile."*
- *"Tighten the hook in Cut 1 based on our retention calibration."*
- *"Looks great in Drift. Move to Resolve."*

---

## 📂 Repository Structure

```text
HeroTake/
├── herotake/                   # Core Python Engine
│   ├── __init__.py             # Package version (0.1.0)
│   ├── cli.py                  # CLI (doctor, install, extract, conform, demo)
│   ├── config.py               # Hardware acceleration & dynamic locator
│   ├── analyzer.py             # Container, EXIF & 10-bit HDR detection
│   ├── audio_scanner.py        # <30ms VAD & Take Quality Classifier
│   ├── audio_processor.py      # Beat detection & -14dB ducking envelopes
│   ├── drift_resolve_bridge.py # Turnkey Drift MCP -> DaVinci FCPXML bridge
│   ├── keyframe_extractor.py   # 48-cell storyboard sheets with HUD timecodes
│   ├── resolve_generator.py    # Zero-gap FCPXML 1.10 & CMX 3600 EDL generator
│   ├── diff_engine.py          # Sub-2ms bidirectional timeline diff auditor
│   ├── overlay_engine.py       # Kinetic branded 32-bit transparent PNG generator
│   └── narrative_engine.py     # Storyteller scripts & 21 viral hook evaluation
│
├── skills/
│   └── herotake-director/      # Primary Interactive Directorial Skill
├── agents/                     # Autonomous Background Subagents
│   ├── herotake-colorist-agent.md
│   └── herotake-analytics-agent.md
├── profiles/channels/          # Pluggable Creator Profiles
│   ├── template.md             # Universal creator starter profile
│   ├── disha.md                # Couple travel & corporate workation DNA
│   └── chopchop.md             # Single-pot culinary sensory DNA
├── integrations/
│   ├── drift/                  # CutWire Drift MCP configuration & recipes
│   ├── davinci_resolve/        # mcp_resolve_server.py & Lua automation scripts
│   └── youtube/                # Sanitized metadata extraction utilities
├── examples/                   # channels.example.json
└── docs/                       # Technical specs & setup guides
```

---

## 📄 License

This project is licensed under the permissive [MIT License](LICENSE).
