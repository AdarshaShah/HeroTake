# Contributing to HeroTake

Thank you for your interest in improving HeroTake!

## Ways to Contribute

1. **Channel Profiles**: Add new creator persona templates in `profiles/channels/`.
2. **Hook Formulas**: Contribute proven high-retention narrative hooks to `herotake/narrative_engine.py`.
3. **Color Science**: Add new Color Space Transform presets or film emulation profiles in `agents/herotake-colorist-agent.md`.
4. **NLE Bridges**: Improve integration with CutWire Drift, DaVinci Resolve, Final Cut Pro, or Premiere.

## Guidelines

- Ensure `herotake demo` passes before submitting pull requests.
- Avoid external binary dependencies beyond standard FFmpeg.
- Maintain dynamic path resolution; do not introduce system-specific paths.
