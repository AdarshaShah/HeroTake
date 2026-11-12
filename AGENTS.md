# HeroTake: Universal AI Agent Directive

This file defines the mandatory operational directives for AI agents (Antigravity, Claude Code, Cursor, Windsurf) interacting with the **HeroTake** codebase.

---

## 🏛️ Core Architectural Pipeline

HeroTake operates on a 3-tier hybrid workflow:

1. **Stage 1: Offline Audit & Ingestion (Python Engine)**:
   - Run `herotake extract --dir "<MEDIA_DIR>"` to extract 48-cell storyboard contact sheets.
   - Run the in-memory acoustic VAD scanner (`herotake/audio_scanner.py`) in <30ms per clip.
   - Categorize clips into `hero_take`, `aborted_take`, and `pure_visual_broll` (never penalize silent scenic footage).

2. **Stage 2: 1-Shot Timeline Assembly in CutWire Drift (Drift MCP)**:
   - Populate Track 0 (Kinetic Overlays), Track 1 (Subtitles), Track 2 (Hero Video Takes), and Track 3 (Music Bed).
   - Apply two-pass stabilization (`smoothing: 25, tripod: false`) to avoid excessive cropping.
   - Set In/Out work area matching the cut duration.

3. **Stage 3: Review & The DaVinci Resolve Gate**:
   - **Tier 1 (Social Finish)**: Conclude and export directly from CutWire Drift.
   - **Tier 2 (Cinema Master - STRICT RESOLVE GATE)**: Compile `project_timeline.fcpxml` and EDL markers **ONLY** when the creator explicitly commands: `"move to Resolve"`.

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
