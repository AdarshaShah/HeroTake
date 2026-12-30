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
     - **🛑 Breakpoint 1A (Clip Selection Dashboard FIRST)**: Compile `<PROJECT_DIR>/storyboard_dashboard.html` (share the full copy-pasteable Windows path; never duplicate in `.gemini/brain/`) in **Phase 1A: Clip Selection Mode** with embedded `<video>` players and scrubbing proxies (`src_*.mp4`, `cut_*.mp4`, `alt_*.mp4`, `full_preview_reel.mp4`). Only `updated_segments` from `notes.json` carry forward (**Updated Cut-List Source of Truth Law**).
     - **🛑 Breakpoint 1B (Synchronized Script, Teleprompter & Overlay Selection Gate)**: Once clips are confirmed, synthesize `narrative_script.md` at **130–138 WPM** (`~2.25 words/sec`), update `storyboard_dashboard.html` to Teleprompter Mode, compile `<PROJECT_DIR>/voiceover_studio.html`, and **prompt the creator to select an Overlay Design** from the **Overlay Selector Matrix** (`11` presets). Always verify human VO (`voiceover.wav` / `vo.wav`) before Resolve assembly.

2. **Stage 2: Post-Voiceover DaVinci Resolve Assembly**:
   - Immediately after voiceover ingestion (`voiceover.wav` / `vo.wav` confirmed at Breakpoint 1), assemble directly into **DaVinci Resolve Studio 21.2+**:
     - **Primary: Native DaVinci Resolve Studio MCP (`ResolveMCP.exe`)**: Connect via Blackmagic's native `ResolveMCP.exe` (`davinci-resolve` MCP) to active DaVinci Resolve Studio, creating the project, importing media bins, applying `Laptop_IrisXe_FastVertical_60fps` (`720×1280 @ 60fps` edit + Smart Render Cache; **`1080×1920 @ 60fps` final Deliver export**), enforcing the selected Overlay preset, and constructing the timeline in-place.
     - **Offline Interchange Fallback (STOP & Ask First)**: If Resolve Studio MCP is not connected, **NEVER silently fall back** to manual FCPXML. **STOP and inform the creator**, and only generate the offline bundle (`project_timeline.fcpxml`, `project_markers.edl`, `.srt`, `overlays/`) after explicit confirmation.
   - **Multi-Track Sound Hierarchy (Canonical Track Map A)**:
     - **Track A1**: `Scratch_Audio_Muted` (camera scratch audio muted)
     - **Track A2**: `Background_Music` (ducked to `-18 dB` under speech, `-4 dB` breathing room, muted/dipped on L-Cuts)
     - **Track A3**: `SFX_Crunch` / Ambient Foley & kept live L-Cuts (`0 dB`)
     - **Track A4**: `Master_Dialogue_VO` (solo) or `VO_Divya` (dual-layer, `-16.0 LUFS`)
     - **Track A5**: `VO_Adarsha` (dual-layer, individual trimmed clips, `-16.0 LUFS`)
     - **Track A6**: `VO_Master_Ref` (muted dual-layer safety reference)

3. **Stage 3: Interactive Review & Persistent Feedback Learner**:
   - **Direct Resolve Playback Review**: Review playback directly on the DaVinci Resolve timeline.
   - **Persistent Directorial Feedback Learner**:
     - Whenever the creator critiques an edit, requests adjustments, or modifies pacing/sound/graphics in chat:
       1. Apply the immediate edit in the active DaVinci Resolve timeline.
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
- **Brand Strategist Skill**: `disha-youtube-strategist` (canonical in `skills/disha-youtube-strategist/`, mirrored to `~/.gemini/config/skills/disha-youtube-strategist/`).
- **Autonomous Background Subagents**:
  - `herotake-colorist-agent`: Computes DaVinci Wide Gamut transforms, Rec.2020 / HLG tone-mapping, and Kodak 2383 LUT directives.
  - `herotake-analytics-agent`: Ingests YouTube Studio CSV exports and produces `retention_calibration.json`.

---

## 📁 Repository Conventions & Git Synchronization

- **Channel Profiles**: Placed in `profiles/channels/<name>.md`. Dynamically loaded by passing `--channel <name>`.
- **Workspace Constitution**: `Videos/GEMINI.md` is mirrored to `HeroTake/GEMINI.md`.
- **Skills Mirroring**: All HeroTake skills (`skills/herotake-director/`, `skills/disha-youtube-strategist/`) are canonical here and mirrored byte-for-byte to `~/.gemini/config/skills/`.
- **Portability**: Never hardcode user paths. Use `Path.home() / "Videos"` or project-relative directories.
- **Security**: Never commit `.json` credentials or raw media files.
- **Continuous Local Git Synchronization**:
  * Any modifications to skills (`skills/herotake-director`), channel profiles (`profiles/channels/`), CLI tools, or narrative/overlay engine code must ALWAYS be updated and tracked in this local git repository (`C:\Users\91947\HeroTake`).
  * AI agents must stage and commit architectural changes and features locally with clear conventional commit messages (`feat:`, `fix:`, `docs:`, `refactor:`) so all historical changes are captured.
  * The local repository remains on `main`, tracked and ready for the creator to execute `git push origin main` on demand.
