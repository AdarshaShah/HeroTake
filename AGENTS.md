# HeroTake: Universal AI Agent Directive

This file defines the mandatory operational directives for AI agents (Antigravity, Claude Code, Cursor, Windsurf) interacting with the **HeroTake** codebase.

---

## 🏛️ Core Architectural Pipeline

HeroTake operates on a 3-tier hybrid workflow:

1. **Stage 1: Offline Audit & Ingestion (Multi-Vector Perception Engine)**:
   - Run `herotake extract_keyframes --dir "<MEDIA_DIR>"` (or alias `herotake extract`) to generate **Ultra 96-cell storyboard contact sheets** (24.0s @ 4 FPS / 250ms cadence on 1920px canvas).
   - Evaluate clips via composite multi-vector scoring: Visual Aesthetics ($w_{\text{visual}} \approx 0.60$), Acoustic Telemetry ($w_{\text{acoustic}} \approx 0.25$), and Pacing Fit ($w_{\text{pacing}} \approx 0.15$).
   - Enforce **Zero Silence Penalty**: pure visual B-roll receives neutral baseline 82.0 with zero penalty.
   - Enforce **B-Roll Spoken Discussion Tri-Vector Alignment**:
     - Type 1: Production Noise & Accidental Chatter $\to$ Mute Track A2 (-99dB).
     - Type 2: Environmental / Diegetic Dialogue $\to$ Foley texture on Track A2 (-15dB).
     - Type 3: Spontaneous Banter & Organic Reactions $\to$ Spotlight on Track A2 (0dB, L-Cut candidate; pause studio VO).

2. **Stage 2: 1-Shot Timeline Assembly in CutWire Drift (Drift MCP)**:
   - Build 1-shot rough cuts across 5 tracks: Track 0 (Kinetic Overlays), Track 1 (Subtitles), Track 2 (Hero Video Takes), Track 3 (Voiceover), and Track 4 (Music Bed).
   - Apply two-pass stabilization (`smoothing: 25, tripod: false`) to avoid excessive cropping.
   - Set In/Out work area matching the cut duration with `set_loop_work_area: true`.
   - Auto-save `<Project_Name>.drift` bundle in the project directory.

3. **Stage 3: Review & Deterministic Interchange Gate (DaVinci Resolve & Remotion)**:
   - **Tier 1 (Social Finish)**: Conclude and export directly from CutWire Drift.
   - **Tier 2 (Cinema Master & Remotion Interchange - STRICT GATE)**: Compile `project_timeline.fcpxml` (with 3-track sound hierarchy), EDL markers, and `remotion_timeline.json` **ONLY** when the creator explicitly commands: `"move to Resolve"`.
   - **Resilient Fallback**: Conforming queries live Drift MCP stdio, with automated fallback to the local `.drift` bundle or `directorial_plan.json`.

---

## 🤖 Interactive Skill & Background Subagents

- **Primary Interactive Skill**: `herotake-director` (or `/herotake-director`) is the sole conversational director talking directly with the creator.
- **Autonomous Background Subagents**:
  - `herotake-colorist-agent`: Computes DaVinci Wide Gamut transforms, Rec.2020 / HLG tone-mapping, and Kodak 2383 LUT directives.
  - `herotake-analytics-agent`: Ingests YouTube Studio CSV exports and produces `retention_calibration.json`.

---

## 📁 Repository Conventions

- **Channel Profiles**: Placed in `profiles/channels/<name>.md`. Dynamically loaded by passing `--channel <name>`.
- **Portability**: Never hardcode user paths. Use `Path.home() / "Videos"` or project-relative directories.
- **Security**: Never commit `.json` credentials or raw media files.
