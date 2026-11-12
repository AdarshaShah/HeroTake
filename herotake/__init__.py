"""
HeroTake: Autonomous AI Video Editing & Directorial Suite
- <30ms In-Memory Acoustic Scanner & Hero Take Classifier (Bloopers vs B-roll)
- 48-Cell Storyboard Contact Sheets with HUD Timecodes
- 1-Shot Timeline Assembly in CutWire Drift via Live MCP
- Strictly Gated Cinema Conform to DaVinci Resolve (Zero-gap FCPXML 1.10 & CMX 3600 EDL)
- Pluggable Creator Brand Profiles & Automated Kinetic Overlay Generator
"""

__version__ = "0.1.0"

from .catalog_manager import record_clip_audit, get_clip_audit
