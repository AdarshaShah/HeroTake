# HeroTake: Claude Code Reference

## Common CLI Commands

- `pip install -e .` : Install HeroTake in editable development mode.
- `herotake doctor` : Check system prerequisites (FFmpeg, GPU acceleration, Drift, Resolve).
- `herotake install` : Deploy skills and subagents into AI assistant configurations.
- `herotake demo` : Run the 5-second end-to-end synthetic pipeline smoke test.
- `herotake inspect --dir "<DIR>"` : Triage camera metadata, CFR/VFR, HDR, and sample rates.
- `herotake extract_keyframes --dir "<DIR>"` : Extract 48-cell storyboard sheets and run audio VAD.
- `herotake conform --output "<DIR>"` : Read locked cuts from Drift MCP and compile DaVinci Resolve FCPXML.

## Development Rules

1. Always use Python 3.10+ standard libraries and NumPy vectorization for performance.
2. Keep `audio_scanner.py` execution latency under 30ms per clip.
3. Preserve the strict Resolve Gate: never compile `.fcpxml` or `.edl` unless the user explicitly says "move to Resolve".
