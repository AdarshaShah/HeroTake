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
    User([Creator / User]) <-->|Directorial Dialogue & Breakpoints| Director[herotake-director]
    
    subgraph S1["Phase 1A: Multi-Vector Take Perception & Clip Selection"]
        VAD["audio_scanner (<30ms VAD & Foley Scoring)"]
        KFE["keyframe_extractor (96-cell Storyboards @ 4 FPS)"]
        ClipDash["storyboard_dashboard.html (Phase 1A: Clip Selection Review)"]
    end
    
    subgraph BP1A["🛑 BREAKPOINT 1A: Visual Clip Approval & Alternate Swapping Gate"]
        ReviewClips["Creator Approves Visual Sequence & Swaps Takes (notes.json)"]
    end

    subgraph S1B["Phase 1B: Synchronized Script Synthesis & Teleprompter"]
        ScriptSync["Cinematic Script Synthesis (narrative_script.md)"]
        PrompterDash["storyboard_dashboard.html (Phase 1B: Synchronized Teleprompter)"]
        VO["Creator Records Human Voiceover (voiceover.wav)"]
    end

    subgraph S2["Phase 2: Modular Post-Voiceover Assembly"]
        Route1["Route 1: CutWire Drift (540x960 @ 60fps)"]
        Route2["Route 2: DaVinci Resolve Timeline Package (FCPXML 1.10)"]
        Route3["Route 3: DaVinci Resolve Studio MCP (DEFAULT: Live Stdio Session)"]
    end
    
    subgraph S3["Phase 3: Interactive Review & Persistent Feedback Learner"]
        Memory["Persistent Directorial Memory (Auto-learns critique rules into channel profiles)"]
        ConformGate{"🛑 Cinema Conform Gate ('move to Resolve')"}
        Resolve["DaVinci Resolve Cinema Conform Alt+A (DWG / Rec.2020 / Kodak 2383)"]
    end

    subgraph S4["Phase 4: Dual-Platform Publishing Flow"]
        SocialPkg["Fresh Social Package (youtube_social_package.md)"]
        PublishGate{"🛑 Creator Review & Confirmation Gate"}
        Upload["Publishing Actions: YouTube Studio & Instagram Studio MCPs"]
    end

    subgraph Subagents["Autonomous Background Subagents (invoke_subagent)"]
        Color["herotake-colorist-agent\n(DWG / Rec.2020 / Kodak 2383)"]
        Analytics["herotake-analytics-agent\n(Retention Cliffs / Calibration)"]
    end

    Director --> S1
    S1 --> BP1A
    BP1A <-->|Visual Sequence Approval| User
    BP1A -->|Confirmed Clips| S1B
    S1B <-->|Teleprompter & VO Drop| User
    S1B -->|Confirmed Voiceover| S2
    S2 --> S3
    ConformGate -->|Yes| Resolve
    S3 --> S4
    PublishGate -->|Confirmed| Upload
    Director -.->|Offloads Color Science| Color
    Director -.->|Offloads Retention Analytics| Analytics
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

### 2. Two-Stage Breakpoint 1 Protocol (Clips First, Script Second)
- **Phase 1A: Visual Clip Selection Dashboard FIRST**: Generates `storyboard_dashboard.html` in **Clip Selection Mode** *before* generating the voiceover script. The creator visually verifies all candidate shots, inspects durations and alternate candidate takes, and clicks `[Approve Clip ✓]` or `[Swap Take ↺]`.
- **Phase 1B: Synchronized Voiceover Script & Teleprompter**: Only after clips are confirmed, `narrative_script.md` is synthesized specifically customized to the approved shots and exact timings. The dashboard updates to **Teleprompter Mode** for seamless voiceover recording. Zero out-of-sync lines, zero wasted tokens.

### 3. Modular Post-Voiceover Assembly (Strict Default to Route 3)
- Immediately after voiceover ingestion, offers 3 modular assembly paths:
  - **Route 1: CutWire Drift**: 1-shot rough cut in Drift (`540x960 @ 60fps`, 5 tracks).
  - **Route 2: DaVinci Resolve Timeline Package (FCPXML 1.10)**: Offline interchange package (`project_timeline.fcpxml`, `project_markers.edl`, subtitle `.srt`, and alpha overlays) for zero-hang `Alt+A` import.
  - **Route 3: DaVinci Resolve Studio MCP (Live Session - DEFAULT)**: Connects via live MCP stdio to active DaVinci Resolve Studio, applies the `Laptop_IrisXe_FastVertical_60fps` preset, and constructs the timeline automatically.
- **No Drift Stabilization (Strict Directorial Rule)**: NEVER apply stabilization (`stabilize_clip`, smoothing, or tripod mode) to video clips in CutWire Drift. Raw camera motion is preserved intact to avoid warping, edge stretching, or cropping.
- **Strict 3-Track Sound Hierarchy**:
  - **Track A1**: Voiceover Narrative Spine (`lane="-1"`)
  - **Track A2**: Ambient Foley & Live Reaction (`lane="-2"`, muted in pure VO mode)
  - **Track A3**: Background Music Bed (`lane="-3"`, ducked dynamically under speech)

### 4. Persistent Directorial Feedback Learner
- **Self-Improving Memory Engine**: Whenever the creator critiques an edit, requests adjustments, or rejects a beat:
  1. Applies the immediate timeline edit.
  2. Analyzes the underlying editorial root cause (*reason, not just fix*).
  3. Commits the crystallized rule into the active channel profile (`profiles/channels/<channel>.md`) under `## 🧠 Persistent Directorial Memory & Learned Rules` and records the change in the `Directorial Feedback Changelog`.
  4. Automatically pre-ingests learned rules into all future episode drafts.

### 5. Phase 4: Dual-Platform Publishing Suite (Review & Confirmation Gate)
- **Trigger**: Command *"publish this video"*, *"publish to channel"*, or *"publish"*.
- **Channel Routing**:
  - `disha`: YouTube `@dishaMilHiGayi`, Instagram `@dishamilhigayi`
  - `chopchop`: YouTube `@chopchopready`, Instagram `@chop.chop.ready`
- **Mandatory Review Gate**: Generates `youtube_social_package.md` freshly from the final locked cut (0 tokens wasted prematurely). Presents title options, description, hashtags, and cover frame in chat. **Never uploads automatically without explicit creator confirmation**.
- **Actions**: Executes dual publishing via `youtube-studio` and `instagram-studio` MCP servers only upon confirmation.

### 6. Pluggable Channel Brand Profiles
- Store your channel's narrative rules, host archetypes, vocal rhythm, and visual aesthetics in modular Markdown profiles (`profiles/channels/`):
  - `disha.md`: Corporate couple travel dynamics, highway snack audit, and vulnerable storytelling.
  - `chopchop.md`: High-efficiency single-pot culinary pacing and sensory sound cues.
  - `template.md`: Universal starter template for any new creator.

### 7. Frictionless YouTube Analytics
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
