# Video Editing & Workspace Directorial Rules

Whenever the user asks to edit videos, create a short/reel, or assemble footage in this workspace:

1. **Activate HeroTake Directorial Workflow & Multi-Vector Perception**:
   - Follow the `/herotake-director` skill workflow for all timeline assembly, multi-vector shot auditing, surroundings-aware 3D overlays, canonical menu audits, and DaVinci Resolve Studio operations.
   - **Multi-Vector Shot Selection Engine (Visual-First Law)**:
     - **Visuals Lead**: Visual aesthetics, framing, motion stability, lighting, and facial/emotional micro-moments are the primary drivers of shot selection ($w_{\text{visual}} \approx 0.60$).
     - **Default 4 FPS & Ultra 96-Cell Storyboards Everywhere**: All computer vision audits, aesthetic peak detection, and contact sheet storyboard extractions default strictly to **4 frames per second (4 FPS / 0.25s cadence)** and **Ultra Density (96 cells per page = 24.0s @ 1920px canvas)**. This guarantees capturing the true apex of human facial micro-expressions (smiles, laughs, reactions) and eliminates blinks or awkward mid-word frames while preserving comprehensive 24-second timeline coverage per sheet.
     - **Audio is an Informative Vector, NOT the Decision Factor or Veto**: Audio telemetry (speech clarity, laughter, Foley, room tone) serves as an acoustic feature vector ($w_{\text{acoustic}} \approx 0.25$).
     - **Zero Silence Penalty**: Pure visual B-roll, nature ambiance, and visual holding poses with silence or room tone receive full neutral acoustic baselines (82.0) with zero penalty. Trailing silence after speech must NEVER truncate visual action or label a take as "aborted".
     - **B-Roll Spoken Discussion Tri-Vector Alignment**:
       * **Type 1: Production Noise & Accidental Chatter** (cameraman breathing, "is it recording?", gimbal handling) $\to$ **Mute Track A2** ($-\infty\text{ dB}$, EDL marker: `🔇 MUTE CAMERA MIC`). Studio Voiceover (A1) and Music (A3) drive cleanly.
       * **Type 2: Environmental / Diegetic Dialogue** (street vendor calls, waiter, crowd murmur, temple chanting) $\to$ **Dip Track A2 to $-15\text{ dB}$** (EDL marker: `🍃 DIEGETIC FOLEY (-15dB)`) under Voiceover to add sensory atmospheric realism without competing with narration.
       * **Type 3: Candid Banter & Organic Reactions (L-Cut / J-Cut Gold)** (spontaneous couple laughter, genuine jokes, unscripted reactions while filming B-roll) $\to$ **Spotlight on Track A2 at $0\text{ dB}$** (EDL marker: `🎙️ CANDID BANTER (L-Cut)`). **Pause/duck studio Voiceover (A1)** so the raw couple chemistry is featured unobstructed while visuals remain on the scenic B-roll.
   - **Two-Stage Breakpoint 1 Protocol (Clips First, Script Second)**:
     * **🛑 Breakpoint 1A: Interactive Clip Selection Dashboard (BEFORE Script Generation)**:
       - Before synthesizing the voiceover script and before recording audio, compile `<PROJECT_DIR>/storyboard_dashboard.html` in **Phase 1A Clip Selection Mode** (with embedded HTML5 `<video>` players, full-source scrubbing proxies `previews/src_*.mp4`, `cut_*.mp4`, `alt_*.mp4`, and `full_preview_reel.mp4`).
       - **Single Episode-Folder & Windows Copy-Paste Path Law**: Always compile `<PROJECT_DIR>/storyboard_dashboard.html` (and `voiceover_studio.html`) inside `<Project_Dir>/`. Never create duplicate dashboard links in `.gemini/brain/`. Always provide the full copy-pasteable Windows path (e.g. `C:\Users\91947\Videos\...\storyboard_dashboard.html`) so the creator can open it in Chrome/Edge (clicking `file:///` opens Antigravity's internal preview pane, which blocks local `<video>` playback).
       - **Bake-In Algorithmic Go / No-Go Pre-Flight Feasibility Scorecard Directly into Dashboard**:
         * Predictive viral retention feasibility score (0–100%) and verdict badge embedded prominently at the very top of `storyboard_dashboard.html` so the creator never needs to open or refer to another file.
         * Evaluates the 5 Retention Vectors:
           1. **Hook Viability (35% weight)**: Cut 01 aesthetic score, duration (<2.5s), and immediate sensory action/anchor in the first 2 seconds.
           2. **Focal Length Diversity (25% weight)**: Balanced distribution across Macro/ECU, Close-Up, Wide, and Medium to eliminate single-angle boredom.
           3. **Sensory Foley / Sound Potential (15% weight)**: Detection of acoustic sizzles, crunches, pops, cheese stretches, or live candid couple banter.
           4. **Narrative Arc Coherence (15% weight)**: Clear 5-stage transformation (Hook → Location/Vibe → Kitchen/Craft → Hero Dish → Outro/Loop).
           5. **Cut Density & Pacing Reserve (10% weight)**: Fast short-form pacing target (1.2s–2.2s avg cut tempo) across 10–18 candidate cuts.
         * Visual Verdict Tiers:
           - 🟢 **CLEAR GO (85–100%)**: Viral Velocity Prime — high conversion & completion odds. Proceed directly to voiceover synthesis.
           - 🟡 **CONDITIONAL GO / PIVOT (65–84%)**: Viable foundation, but requires editorial compensation (speed ramp, tight 1.5s cuts, punchy Foley).
           - 🔴 **NO-GO (<65%)**: Critical retention elements missing (weak hook or monotonous focal length). Recommend filming pickup shots before proceeding.
       - **Updated Cut-List Source of Truth Law**: Once the creator approves clips, trims boundaries, or swaps takes (`notes.json`), ONLY the resulting updated cuts (`updated_segments`) may be used in all downstream stages. Pre-review trims, rejected clips, or replaced takes must never resurface.
     * **🛑 Breakpoint 1B: Synchronized Voiceover Script, Teleprompter & Overlay Design Gate**:
       - Only after the creator approves the visual clip selection is `narrative_script.md` synthesized, guaranteeing the voiceover script is 100% in sync with the confirmed clips, visual actions, and timings.
       - **Strict Natural Pace & Token Budget Law**: Target **130–138 WPM** (`~2.25 words/sec`, `max_words = floor(duration_sec * 2.25)`) for natural `1.0x` conversational delivery. Never over-pack dense lines into short cuts.
       - `storyboard_dashboard.html` updates to **Phase 1B Teleprompter Mode**, AND a dedicated distraction-free **`<PROJECT_DIR>/voiceover_studio.html`** teleprompter & recording studio is compiled.
       - **Mandatory Overlay Selection Gate (Everyday + Gaming Cafe Matrix)**: During voiceover presentation and recording, ALWAYS ask the creator to select the overlay design style for the video based on the **Overlay Selector Matrix** (`Everyday Gold`, `Arcade Cafe`, `Road Trip`, `Acid Cyber`, `Quiet Luxury`, `Chili Bistro`, `Tokyo Cobalt`, `Western Ghats`). Display or link the interactive selector and capture the creator's choice (font pairing, colors, overlap tuck, and halo blur).
       - **Mandatory Pre-Resolve Human VO Check**: The creator records human voiceover (`voiceover.wav` / `vo.wav`) at natural `1.0x` pace reading from `voiceover_studio.html` and confirms the overlay preset before moving to timeline assembly. NEVER silently substitute AI/TTS voices.
   - For channel-specific episodes (e.g. *Disha Mil Hi Gayi*), also honor the channel profile in `profiles/channels/` and the local folder constitution in `Disha Mil Hi Gayi/GEMINI.md`.


2. **Single-Folder Project Architecture & Raw Media Hygiene**:
   - **One Unified Project Folder (`Videos/<Channel>/<Project_Name>/` or `Videos/<Project_Name>/`)**:
     * Every project lives inside **one single folder** containing both its raw footage subfolder and all AI-generated assets:
       - **Raw Footage Subfolder (`<Project_Dir>/raw_clips/`)**:
         - Contains **STRICTLY original raw camera files** (`VID...mp4`, raw card dumps). If raw clips are placed in `<Project_Dir>/` root, move them into `<Project_Dir>/raw_clips/` before processing.
         - **Purge-Ready by Design**: The creator can delete `<Project_Dir>/raw_clips/` anytime to free up SSD space after editing.
         - **Zero Generation Ingress**: NEVER write generated files, scripts, audio mixes, overlays, manifests, or exports into `raw_clips/`.
       - **Project Root (`<Project_Dir>/`)**:
         - **ALL AI-generated assets MUST be created and stored directly in `<Project_Dir>/`**:
           - Directorial plans (`directorial_plan.json`), narrative scripts (`narrative_script.md`, `narrative_script.json`), `notes.json`, `canonical_menu.json`
           - Dashboards & previews (`storyboard_dashboard.html`, `voiceover_studio.html`, `previews/`, `temp_keyframes/`)
           - Subtitles (`*_subtitles.srt`), EDL markers (`project_markers.edl`), FCPXML (`project_timeline.fcpxml`)
           - Audio mixes, stems, Foley, and voiceover (`vo_editing/`, `sfx_*.wav`, `master_audio_mix.wav`, `background_music.mp3`)
           - Overlays & motion graphics (`overlays/`, transparent PNGs, ProRes MOVs, Fusion presets)
           - Deliverables (`Deliveries/`)
         - All non-raw media imported into DaVinci Resolve MUST point directly to `<Project_Dir>/` so `raw_clips/` can be purged safely without causing "Media Offline" errors.
   - **Dual Project Architecture: Standalone vs. Series (Mandatory for All Future Videos)**:
     * **Standalone Project** (single recipes, cafés, one-off reels): Keep the flat layout above (`<Project_Dir>/raw_clips/` + all AI outputs directly in `<Project_Dir>/`).
     * **Series Project** (multi-day trips, multi-episode arcs): Use **ONE shared root pool** so raw footage and frame extractions are never duplicated:
       - `project_type.json`, `series_plan.json`, `master_clip_catalog.json`, `series_overview.html`
       - `raw_clips/` (**ONE purge-ready pool** of all raw trip footage — zero AI ingress)
       - `temp_keyframes/` + `keyframe_manifest.json` (extracted **ONCE** across all clips @ 4 FPS Ultra 96-cell)
       - `Photos/` (optional stills; never scanned as video) and `_legacy_catalog/` (archived prior docs/CSVs)
       - `episodes/EPXX_<slug>/` — Full episodes (e.g. `16:9` Disha), referencing `../../raw_clips/` & `../../temp_keyframes/`
       - `point_videos/<category>_<slug>/` — Dedicated `9:16` Shorts/Reels built from tagged clips to carry traffic to full episodes
     * **Default Point-Video Channel Routing Rule**:
       - **Food / Restaurant / Café / Bakery** (`restaurant`, `cafe`, `food`, `bakery`, `street_food`) $\to$ **Chop Chop Ready (`@chopchopready`)**, preset `chili_bistro`, `funnel_mode: cross_channel_collab` (description + pinned comment + credit linking back to the matching Disha full episode).
       - **Stay / Viewpoint / Attraction / Transit / Experience** (`stay`, `homestay`, `viewpoint`, `attraction`, `transit`) $\to$ **Disha Mil Hi Gayi (`@dishaMilHiGayi`)**, preset `everyday_gold`, `funnel_mode: native_related_video` (YouTube Shorts native Related Video pill pointing to the same-channel full episode).
   - **Drift Deprecated (No More Drift)**:
     * Drift (and `.drift` project files) is completely retired and no longer used.
     * Never generate, reference, or expect `.drift` files in any project.
     * The sole and definitive NLE destination is **DaVinci Resolve Studio 21.2+** via Blackmagic Design's **native built-in `ResolveMCP.exe`** (`davinci-resolve` MCP server — no custom Resolve MCP wrapper).

3. **DaVinci Resolve Studio Post-Voiceover Assembly Architecture**:
   - **Work In-Place Mandate**:
     * **Always edit directly in-place on the primary master timeline** (e.g. `Banerjeeolis_14Cut_Master`).
     * Never create duplicate working timelines (e.g. `_FusionTitles`) that force DaVinci Resolve to invalidate and rebuild the entire project render cache.
     * If a safety snapshot is needed, duplicate the prior state with a `_Backup` suffix, but keep the active master timeline as the primary working sequence.
   - Immediately after voiceover ingestion (`voiceover.wav` / `vo.wav` confirmed at Breakpoint 1), assemble directly into **DaVinci Resolve Studio**:
     * **Primary Mode (Native Resolve Studio 21.2+ MCP)**: Connect via Blackmagic's native `ResolveMCP.exe` (`davinci-resolve` MCP: `run_script`, `describe_timeline`, `get_image`, `get_thumbnails`, `describe_grade`, `search_scripting_api`) to active DaVinci Resolve Studio, automatically creating the project, importing media bins, applying the `Laptop_IrisXe_FastVertical_60fps` preset, and constructing the timeline.
     * **Offline Interchange Fallback (STOP & Ask First)**: If DaVinci Resolve Studio MCP is not connected, **NEVER silently fall back** to manual FCPXML generation. **STOP and inform the creator**, and only generate the offline DaVinci Resolve Timeline Package (`project_timeline.fcpxml`, `project_markers.edl`, subtitle `.srt`, and alpha overlays) after explicit creator confirmation.
   - **Multi-Track Dialogue & Sound Hierarchy**:
     * **Solo Voiceover Projects**:
       - **Track A1**: Camera Scratch Audio (`Scratch_Audio_Muted`, muted)
       - **Track A2**: Background Music Bed (`Background_Music`, ducked under speech)
       - **Track A3**: Ambient Foley / Action SFX (`SFX_Crunch` / Foley)
       - **Track A4**: Solo Voiceover / Story Spine (`Master_Dialogue_VO`)
     * **Dual-Voiceover / Couple Banter Projects (MANDATORY DUAL-LAYER RULE)**:
       - **Track A1**: `Scratch_Audio_Muted` (Phone camera scratch audio strictly muted to eliminate room chatter)
       - **Track A2**: `Background_Music` (Ducked to -18dB during speech, swelling into loop seam)
       - **Track A3**: `SFX_Crunch` / Foley cues (Action SFX aligned to first visual frames)
       - **Track A4**: `VO_Divya` (Divya's dedicated voiceover layer with individual trimmed clips frame-aligned)
       - **Track A5**: `VO_Adarsha` (Adarsha's dedicated voiceover layer with individual trimmed clips frame-aligned)
       - **Track A6**: `VO_Master_Ref` (Muted safety reference master of the full conformed dialogue)
     * **Individual Clip Granularity Mandate**: Never flatten dual dialogue into a single continuous track. Always place each speaker's lines as individual trimmed clips at their exact visual cut frame markers so the creator can adjust clip gain, Fairlight EQ, and timing independently.
     * **Permanent Audio Recording Folder**: The latest user voiceover recording is always located at `C:\Users\91947\Documents\Sound Recordings`. Automatically discover and ingest from this folder.
   - **Enforce Selected Overlay Design Across All Timeline Text Elements**:
     * Apply the overlay preset confirmed by the creator at Breakpoint 1B (11 presets in `OVERLAY_SELECTOR_PRESETS`) across titles, lower thirds, and hook text:
       - **Editorial Tuck Overlap**: Enforce tight line spacing (`Line Spacing: 0.780 – 0.820` or Track V2 / V1 dual-layering) so Line 1 italic descenders overlap Line 2 by ~16px for depth.
       - **Shadow Standard by Format**: Use **Gaming Café Diffuse Halo Shadow** (Element 2 soft glow `Softness: 16.0–18.0`, `Glow: 0.65` + Element 3 ambient drop shadow `Softness: 12.0`, `Opacity: 0.88`) on **short-form kinetic hooks / Text+ overlays**. Use **crisp `Blur 0` directional drop shadows** (`Opacity 75%`, `Distance 4px`) on **Disha Magazine-Editorial Covers, Chapter HUDs, and Outro 4**. Zero harsh comic-book outlines.


4. **Dual-Platform Publishing Constitution (YouTube & Instagram) — Phase 4**:
   - **Command Trigger**: Whenever the user commands *"publish this video"*, *"publish to channel"*, or *"publish"*:
     - **Channel Resolution**:
       * **Disha Mil Hi Gayi** (Travel, couple vlogs, road trips, lifestyle):
         - Target Channel Key: `disha`
         - **YouTube**: `@dishaMilHiGayi` via `youtube_upload_video(channel="disha", ...)`
         - **Instagram**: `@dishamilhigayi` via `instagram_upload_reel(channel="disha", share_to_feed=True, ...)`
       * **Chop Chop Ready** (Recipes, food, culinary, baking):
         - Target Channel Key: `chopchop`
         - **YouTube**: `@chopchopready` via `youtube_upload_video(channel="chopchop", ...)`
         - **Instagram**: `@chop.chop.ready` via `instagram_upload_reel(channel="chopchop", share_to_feed=True, ...)`
     - **Execution Pipeline (Review & Confirmation Gate)**:
       1. Locate the master rendered `.mp4` video in the active project directory.
       2. **Outputs**: Generate `youtube_social_package.md` freshly from the final locked cut (0 tokens wasted prematurely).
       3. **Creator Action (Mandatory Review Gate)**:
          - Present the 3 title options, description, tags, cover frame timestamp, and Instagram caption in chat with direct link to `youtube_social_package.md`.
          - Wait for creator review, feedback, and confirmation (e.g. *"approved, upload"*, *"go with option 1"*).
          - **NEVER upload automatically without explicit creator confirmation**.
       4. **Actions**: Execute dual publishing across `youtube-studio` and `instagram-studio` MCP servers only after confirmation.
       5. Confirm publication and return direct clickable URLs for both platforms.


5. **Persistent Directorial Feedback Learner (Self-Improving Engine)**:
   - **Continuous Memory Mandate**: Whenever the creator critiques an edit, requests adjustments, rejects a beat, or modifies pacing/sound/graphics in chat:
     1. **Apply the Immediate Edit**: Modify the cut, timing, audio, or overlay in the active DaVinci Resolve timeline as requested.
     2. **Perform Root-Cause Analysis (Reason, Not Just Fix)**: Determine the systemic editorial cause behind the user's critique (e.g. *"Why did the hook feel slow?"* $\to$ *"Static shot exceeded 0.8s without camera push-in"*).
     3. **Commit Rule to Active Channel Profile**: Immediately update the active channel profile in `C:\Users\91947\HeroTake\profiles\channels/<channel>.md` under `## 🧠 Persistent Directorial Memory & Learned Rules`:
        - Add the concrete rule under the appropriate category (`Visuals & Framing`, `Audio & Sound Design`, `Typography & Overlays`, or `Pacing & Retention`).
        - Log the entry in the `Directorial Feedback Changelog` table with `Date`, `Episode / Project`, `Raw Creator Feedback`, `Root-Cause Analysis`, and `Crystallized Rule Committed`.
     4. **Pre-Flight Ingestion**: Before assembling any future episode or draft, always load and strictly obey all active learned rules for that channel. Never repeat an editorial mistake once committed to memory.

6. **Mandatory Laptop Hardware Performance Preset (Iris Xe & 4-Core CPU) + `1080p` Final Delivery**:
   - **Enforce Preset Everywhere**: All newly initialized DaVinci Resolve projects, FCPXML imports, and bridge sync operations must enforce the `Laptop_IrisXe_FastVertical_60fps` configuration during editing/review:
     * **Timeline & Proxy Edit Format**: `720x1280 HD 720P @ 60fps` (Vertical resolution enabled) for zero-dropped-frame editing and fast scrubbing on Iris Xe.
     * **Final Deliver Export Resolution**: **Always render final uploads in `1080p`** (`1080x1920 @ 60fps` for vertical 9:16; `1920x1080 @ 60fps` for horizontal 16:9) — never ship a `720p` final upload.
     * **Optimized & Proxy Media**: `DNxHR SQ` (Resolution: `Half`), strictly avoiding ProRes HQ to protect SSD space and bus bandwidth.
     * **Render Cache**: `Smart` mode (`DNxHR SQ`), strictly enabled in DaVinci Resolve Studio with background caching after `3 seconds`.
     * **Background Auto-Caching**: `Composites` and `Fusion Effects` caching strictly enabled in user mode.
   - **Preset Asset Persistence**: Backed up at [Laptop_IrisXe_FastVertical_60fps.xml](file:///C:/Users/91947/Videos/Laptop_IrisXe_FastVertical_60fps.xml) and loaded automatically via `resolve_generator.py` and the native DaVinci Resolve Studio 21.2+ `ResolveMCP.exe` (`davinci-resolve` MCP) upon every conform.

7. **Canonical File Placement, Synchronization & Git Tracking Law**:
   - **Canonical Local Repository**: The master source-controlled codebase resides at `C:\Users\91947\HeroTake` (remote: `https://github.com/AdarshaShah/HeroTake.git`, branch: `main`).
   - **Where Every File Type MUST Live (Zero Misplacement Law)**:
     * **Raw Camera Footage**: `<Project_Dir>/raw_clips/` inside `C:\Users\91947\Videos\<Channel>\<Project_Name>\` or `C:\Users\91947\Videos\<Project_Name>\` (100% pure raw media only — zero AI-generated files).
     * **Episode AI Outputs & Dashboards**: Directly inside `<Project_Dir>/` (storyboards, `storyboard_dashboard.html`, `voiceover_studio.html`, `narrative_script.md`, `notes.json`, `previews/`, `overlays/`, audio stems, FCPXML/EDL/SRT, `Deliveries/`). Never create duplicate dashboards in `.gemini\brain\`.
     * **Skills (`herotake-director`, `disha-youtube-strategist`, etc.)**:
       - Canonical git source: `C:\Users\91947\HeroTake\skills\<skill-name>\`
       - Active runtime mirror: `C:\Users\91947\.gemini\config\skills\<skill-name>\`
       - Whenever editing a skill in either location, **immediately mirror it** to the other so both remain byte-for-byte identical.
     * **Channel Brand Profiles**: `C:\Users\91947\HeroTake\profiles\channels\<channel>.md` (single canonical source).
     * **Workspace & Channel Constitutions**:
       - Master workspace rules: `C:\Users\91947\Videos\GEMINI.md` $\leftrightarrow$ mirrored to `C:\Users\91947\HeroTake\GEMINI.md`.
       - Channel rules: `C:\Users\91947\Videos\Disha Mil Hi Gayi\GEMINI.md` (must stay aligned with `profiles/channels/disha.md` and `Videos/GEMINI.md`).
     * **Core Engine, Docs & Presets**: `C:\Users\91947\HeroTake\herotake\`, `C:\Users\91947\HeroTake\docs\`, `C:\Users\91947\HeroTake\AGENTS.md`.
   - **Mandatory Post-Edit Sync & Local Git Commit**:
     * After ANY edit to skills, channel profiles, `GEMINI.md`, core engine code, or documentation, **verify all mirrors match** and **immediately stage and commit** in `C:\Users\91947\HeroTake` with a conventional commit message (`feat:`, `fix:`, `docs:`, `refactor:`).
     * Never leave uncommitted changes in `C:\Users\91947\HeroTake` at the end of a session, keeping `main` clean and ready for `git push origin main`.

8. **HeroTake CLI Quick Reference & Engineering Rules**:
   - **Common CLI Commands**:
     * `pip install -e .` : Install HeroTake in editable development mode.
     * `herotake doctor` : Check system prerequisites (FFmpeg, GPU acceleration, DaVinci Resolve).
     * `herotake install` : Deploy skills and subagents into Antigravity and DaVinci Resolve.
     * `herotake demo` : Run the 5-second end-to-end synthetic pipeline smoke test.
     * `herotake inspect --dir "<DIR>"` : Triage camera metadata, CFR/VFR, HDR, and sample rates.
     * `herotake extract_keyframes --dir "<DIR>"` (or `herotake extract`) : Extract Ultra 96-cell storyboard contact sheets (`@ 4 FPS` / 24s per sheet) and run acoustic VAD.
     * `herotake analyze --dir "<DIR>"` : Run multi-vector audit, select candidate clips, and render Phase 1A Interactive Clip Dashboard (`storyboard_dashboard.html`).
     * `herotake script --dir "<DIR>"` : Synthesize synchronized voiceover script (`narrative_script.md`) on confirmed clips and update dashboard to Teleprompter Mode + `voiceover_studio.html`.
     * `herotake dashboard --dir "<DIR>"` (or `herotake review`) : Render or open Interactive Storyboard Dashboard.
     * `herotake generate_resolve --dir "<DIR>"` : Compile DaVinci Resolve FCPXML, Fairlight VO cue markers, overlays, and subtitles (only after human VO confirmation & explicit creator fallback consent if Resolve MCP is disconnected).
     * `herotake conform --output "<DIR>"` : Conform cuts directly into DaVinci Resolve.
     * `herotake diff --dir "<DIR>"` : Audit live timeline edits against directorial plan (`< 2 ms`).
     * `herotake publish --channel <name>` : Generate fresh `youtube_social_package.md` and execute Phase 4 dual publishing gate.
     * `herotake audio` (or `vault` / `bgm`) : Browse, search, and manage the 7-Pillar Background Music Vault.
     * `herotake series <init|status|spawn_episode|spawn_point|overview> --dir "<SERIES_DIR>"` : Initialize/manage Series projects (shared `raw_clips/` + one-time `temp_keyframes/` + `episodes/` + `point_videos/` with auto channel routing).
   - **CLI Invocation Note**: Run via `python -m herotake <command>` (if bare `herotake` is not on `PATH`).
   - **Engineering Rules**:
     * Use Python 3.10+ standard libraries and NumPy vectorization for performance.
     * Keep `audio_scanner.py` execution latency under `30ms` per clip.
     * Preserve Breakpoint 1A/1B (Clips First, Script Second, Overlay Selection, Human VO Check) and STOP-and-ask Offline Interchange Fallback.
     * Edit & cache at `720x1280 @ 60fps` (`Smart` Render Cache, `Laptop_IrisXe_FastVertical_60fps`); **final Deliver export at `1080x1920 @ 60fps` (vertical) or `1920x1080 @ 60fps` (horizontal)**.



