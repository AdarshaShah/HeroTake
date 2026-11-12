# HeroTake First-Run Guide & FAQ

Welcome to HeroTake! This guide helps you navigate your first project from raw camera clips to final cut.

---

## 🚀 3-Minute First Run

### Step 1: Pre-flight Verification
Run:
```bash
herotake doctor
```
Ensure Python 3.10+ and FFmpeg are detected with green checkmarks.

### Step 2: Install Agent Capabilities
Run:
```bash
herotake install
```
This registers `/herotake-director` into your AI tools and deploys the background subagents into your agent roster.

### Step 3: Launch in Your Assistant
Open Antigravity, Claude Code, or Cursor and type:
```text
/herotake-director
```
The Director will greet you and guide you through creating your first channel profile or editing your raw clips!

---

## ❓ Frequently Asked Questions

### Do I need a GPU?
No. HeroTake automatically detects Intel Quick Sync Video (QSV), NVIDIA NVENC, or Apple VideoToolbox, and gracefully falls back to CPU encoding (`libx264`/`libx265`) if no hardware GPU encoder is found.

### Do I need DaVinci Resolve Studio (paid)?
No! HeroTake's FCPXML 1.10 and EDL generators are 100% compatible with the **free** version of DaVinci Resolve as well as DaVinci Resolve Studio.

### What if I don't use CutWire Drift?
HeroTake gracefully falls back to direct FCPXML and EDL generation on disk. You can import `project_timeline.fcpxml` directly into DaVinci Resolve, Final Cut Pro, or Adobe Premiere Pro.
