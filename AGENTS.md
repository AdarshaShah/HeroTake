# HeroTake: Universal AI Agent Directive

This file defines the mandatory operational directives for AI agents (Antigravity, Claude Code, Cursor, Windsurf) interacting with the **HeroTake** codebase.

---

## 🏛️ Core Architectural Pipeline

HeroTake operates on a 4-phase hybrid directorial workflow:

1. **Stage 1: Offline Audit & Multi-Vector Take Perception**:
   - Run `herotake extract_keyframes --dir "<MEDIA_DIR>"` (or alias `herotake extract`) to generate **Ultra 96-cell storyboard contact sheets** (24.0s @ 4 FPS / 250ms cadence on 1920px canvas).
   - Evaluate clips via composite multi-vector scoring: Visual Aesthetics ($w_{\text{visual}} \approx 0.60$), Acoustic Telemetry ($w_{\text{acoustic}} \approx 0.25$), and Pacing Fit ($w_{\text{pacing}} \approx 0.15$).
   - Enforce **Zero Silence Penalty**: pure visual B-roll receives neutral baseline 82.0 with zero penalty.
   - Enforce **B-Roll Spoken Discussion Tri-Vector Alignment**:
     - Type 1: Production Noise & Accidental Chatter $\to$ Mute Track A2 (-99dB).
     - Type 2: Environmental / Diegetic Dialogue $\to$ Foley texture on Track A2 (-15dB).
     - Type 3: Spontaneous Banter & Organic Reactions $\to$ Spotlight on Track A2 (0dB, L-Cut candidate; pause studio VO).
   - **Two-Stage Breakpoint 1 Protocol (Clips First, Script Second)**:
     - **🛑 Breakpoint 1A (Clip Selection Dashboard FIRST)**: Compile `storyboard_dashboard.html` in **Phase 1A: Clip Selection Mode** before writing the voiceover script. Creator visually reviews candidate cuts, durations, and alternates, approving clips or swapping takes (`notes.json`).
     - **🛑 Breakpoint 1B (Synchronized Voiceover Script & Teleprompter)**: Once clips are confirmed, synthesize `narrative_script.md` perfectly matched to the approved shots, and re-render `storyboard_dashboard.html` into **Phase 1B: Teleprompter Mode** for voiceover recording (`voiceover.wav`).

2. **Stage 2: Post-Voiceover Assembly (Modular Route Selection)**:
   - Immediately after voiceover ingestion (`voiceover.wav` / `vo.wav` confirmed at Breakpoint 1), the Director prompts the creator to select an assembly path:
     - **Route 1: CutWire Drift**: Build 1-shot rough cut in Drift (`540x960 @ 60fps`, 5 tracks). Ideal for battery conservation, fast mobile review, and instant social finish.
     - **Route 2: DaVinci Resolve Timeline Package (FCPXML 1.10)**: Compile offline interchange bundle (`project_timeline.fcpxml`, `project_markers.edl`, subtitle `.srt`, and alpha overlays) for clean zero-hang `Alt+A` import.
     - **Route 3: DaVinci Resolve Studio MCP (Live Session)**: Connect via live MCP stdio to active DaVinci Resolve Studio, creating the project, importing media bins, applying the `Laptop_IrisXe_FastVertical_60fps` preset, and laying down the timeline automatically.
     - **Strict Default Route Policy**: If the creator confirms voiceover without specifying an assembly path, **default strictly to Route 3 (Resolve Studio MCP)**.
   - **No Drift Stabilization (Strict Directorial Rule)**: NEVER apply stabilization (`stabilize_clip`, smoothing, or tripod mode) to video clips in CutWire Drift. Keep raw camera motion intact and bypass Drift's stabilization engine completely to avoid unpredictable warping, edge stretching, zoom cropping, or motion artifacts.
   - **Strict 3-Track Sound Hierarchy**:
     - **Track A1**: Voiceover / Story Spine (`lane="-1"`)
     - **Track A2**: Ambient Foley & Live Reaction (`lane="-2"`, muted in pure VO mode)
     - **Track A3**: Background Music Bed (`lane="-3"`, ducked dynamically under speech)

3. **Stage 3: Interactive Review, Feedback Learner & Interchange Gate**:
   - **Tier 1 (Social Finish)**: Conclude and export directly from CutWire Drift.
   - **Tier 2 (Cinema Master & DaVinci Resolve Interchange - STRICT GATE)**: Compile `project_timeline.fcpxml`, EDL markers, and Remotion specs **ONLY** when the creator explicitly commands: `"move to Resolve"`.
   - **Persistent Directorial Feedback Learner**:
     - Whenever the creator critiques an edit, requests adjustments, or modifies pacing/sound/graphics in chat:
       1. Apply the immediate edit in the active Drift/Resolve timeline.
       2. Perform root-cause analysis (*reason, not just the fix*).
       3. Commit the crystallized rule to the active channel profile (`profiles/channels/<channel>.md`) under `## 🧠 Persistent Directorial Memory & Learned Rules` and update the `Directorial Feedback Changelog`.
       4. Pre-flight ingestion: All future episodes automatically ingest and obey these rules.

4. **Phase 4: Dual-Platform Publishing Flow (Review & Confirmation Gate)**:
   - **Command Trigger**: Triggered when the creator commands *"publish this video"*, *"publish to channel"*, or *"publish"*.
   - **Channel Resolution**:
     - `disha`: YouTube `@dishaMilHiGayi`, Instagram `@dishamilhigayi`
     - `chopchop`: YouTube `@chopchopready`, Instagram `@chop.chop.ready`
   - **Execution Pipeline (Review & Confirmation Gate)**:
     1. Locate master rendered `.mp4`.
     2. Generate `youtube_social_package.md` freshly from the final locked cut (0 tokens wasted prematurely).
     3. **Mandatory Creator Review Gate**: Present title options, description, hashtags, and cover frame in chat with direct link to `youtube_social_package.md`. **NEVER upload automatically without explicit creator confirmation**.
     4. Execute upload via `youtube_upload_video` and `instagram_upload_reel` only after confirmation.
     5. Deliver live platform URLs.

---

## 🤖 Interactive Skill & Background Subagents

- **Primary Interactive Skill**: `herotake-director` (or `/herotake-director`) is the sole conversational director talking directly with the creator.
- **Autonomous Background Subagents**:
  - `herotake-colorist-agent`: Computes DaVinci Wide Gamut transforms, Rec.2020 / HLG tone-mapping, and Kodak 2383 LUT directives.
  - `herotake-analytics-agent`: Ingests YouTube Studio CSV exports and produces `retention_calibration.json`.

---

## 📁 Repository Conventions & Git Synchronization

- **Channel Profiles**: Placed in `profiles/channels/<name>.md`. Dynamically loaded by passing `--channel <name>`.
- **Portability**: Never hardcode user paths. Use `Path.home() / "Videos"` or project-relative directories.
- **Security**: Never commit `.json` credentials or raw media files.
- **Continuous Local Git Synchronization**:
  * Any modifications to skills (`skills/herotake-director`), channel profiles (`profiles/channels/`), CLI tools, or narrative/overlay engine code must ALWAYS be updated and tracked in this local git repository (`C:\Users\91947\HeroTake`).
  * AI agents must stage and commit architectural changes and features locally with clear conventional commit messages (`feat:`, `fix:`, `docs:`, `refactor:`) so all historical changes are captured.
  * The local repository remains on `main`, tracked and ready for the creator to execute `git push origin main` on demand.
