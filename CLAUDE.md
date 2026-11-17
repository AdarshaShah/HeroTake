# HeroTake: Claude Code Reference

## Common CLI Commands

- `pip install -e .` : Install HeroTake in editable development mode.
- `herotake doctor` : Check system prerequisites (FFmpeg, GPU acceleration, Drift, Resolve).
- `herotake install` : Deploy skills and subagents into AI assistant configurations.
- `herotake demo` : Run the 5-second end-to-end synthetic pipeline smoke test.
- `herotake inspect --dir "<DIR>"` : Triage camera metadata, CFR/VFR, HDR, and sample rates.
- `herotake extract_keyframes --dir "<DIR>"` (or `herotake extract`): Extract Ultra 96-cell storyboard contact sheets (@ 4 FPS / 24s per sheet) and run acoustic VAD.
- `herotake analyze --dir "<DIR>"` : Run multi-vector audit, select candidate clips, and render Phase 1A Interactive Clip Dashboard (`storyboard_dashboard.html`).
- `herotake script --dir "<DIR>"` : Synthesize synchronized voiceover script (`narrative_script.md`) on confirmed clips and update dashboard to Teleprompter Mode.
- `herotake dashboard --dir "<DIR>"` (or `herotake review`): Render or open Interactive Storyboard Dashboard (Clip Selection or Teleprompter mode).
- `herotake generate_resolve --dir "<DIR>"` : Compile DaVinci Resolve FCPXML, Fairlight VO cue markers, and subtitles.
- `herotake conform --output "<DIR>"` : Read locked cuts from live Drift MCP stdio and compile DaVinci Resolve FCPXML.
- `herotake publish --channel <name>` : Generate fresh `youtube_social_package.md` and execute Phase 4 dual publishing gate.

## Development Rules

1. Always use Python 3.10+ standard libraries and NumPy vectorization for performance.
2. Keep `audio_scanner.py` execution latency under 30ms per clip.
3. Preserve the strict Resolve Gate: never compile `.fcpxml` or `.edl` until voiceover is confirmed and the user explicitly chooses Route 2 or Route 3.
4. No Drift Stabilization: NEVER apply stabilization (`stabilize_clip`, smoothing, or tripod mode) in CutWire Drift.
5. Clips First, Script Second (Two-Stage Breakpoint 1): Always render the HTML clip dashboard before synthesizing the voiceover script so narration is 100% in sync with approved visual cuts.
6. Preserve Phase 4 Publishing Gate: Always require creator review before uploading videos.
7. Always Synchronize & Commit Local Git Repository: Ensure any modified skills, engine modules, channel profiles, or documentation are committed locally in `C:\Users\91947\HeroTake` so the creator can push to GitHub remote at will.
