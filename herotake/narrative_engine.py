import os
import json
import math

try:
    from .analyzer import sec_to_smpte_timecode, sec_to_frame_number
except ImportError:
    from herotake.analyzer import sec_to_smpte_timecode, sec_to_frame_number

def get_scene_visual_summary(clip_name, ai_vision=None, metadata=None):
    """
    Generates a concise visual summary describing the shot content.
    Prioritizes Gemini Multimodal Vision analysis if present.
    """
    if ai_vision and isinstance(ai_vision, dict):
        scene_type = ai_vision.get("scene_type", "")
        tags = ai_vision.get("subject_tags", [])
        cinematic = ai_vision.get("cinematic_quality", "")
        
        parts = []
        if scene_type and scene_type != "travel_scene":
            parts.append(scene_type.replace('_', ' ').title())
        if tags and isinstance(tags, list):
            valid_tags = [t.replace('_', ' ') for t in tags if t and t != "outdoors"]
            if valid_tags:
                parts.append(f"Featuring {', '.join(valid_tags)}")
        if cinematic and isinstance(cinematic, str) and cinematic.strip():
            parts.append(cinematic.strip())
            
        if parts:
            desc = ". ".join(parts)
            if not desc.endswith("."):
                desc += "."
            return desc

    clean_name = os.path.splitext(os.path.basename(clip_name))[0].replace('_', ' ').title()
    return f"Dynamic highlight shot from '{clean_name}'."

def generate_cinematic_narrative_script(segments, project_title="Cinematic Reel", target_fps=60.0):
    """
    Synthesizes a high-retention cinematic narrative script for manual voiceover recording.
    Engineered for YouTube Shorts & Instagram Reels:
    - Split Hook (Cut 1 Micro-Detail 0.0s - 1.8s + Cut 2 Scale Reveal 1.8s - 3.5s)
    - Mid-Video Pattern Interrupt (12s - 14s) to overcome the 14s AVD cliff
    - Front-Loaded Hero Climax (18s - 24s) before viewer drop-off
    - Seamless Infinite Loop Outro (25s - 30s) connecting directly back into Cut 1 for >100% APV
    """
    total_segments = len(segments)
    script_segments = []
    accumulated_time = 0.0
    accumulated_frames = 0

    for idx, seg in enumerate(segments):
        clip_path = seg.get('clip_path') or seg.get('filename') or f"Clip_{idx+1}.mp4"
        basename = os.path.basename(clip_path)
        
        start_sec = float(seg.get('start_sec', 0.0))
        end_sec = float(seg.get('end_sec', start_sec + 2.5))
        duration = round(max(0.8, end_sec - start_sec), 2)
        score = float(seg.get('aesthetic_score') if seg.get('aesthetic_score') is not None else 85.0)
        ai_vision = seg.get('ai_vision')
        
        # Check B-roll Spoken Audio Alignment (Type 1: Mute, Type 2: Foley, Type 3: Candid L-Cut)
        audio_action = seg.get("audio_action") or seg.get("acoustic_vector", {}).get("audio_action")
        audio_category = seg.get("audio_category") or seg.get("acoustic_vector", {}).get("broll_audio_category")
        is_lcut = seg.get("is_l_cut_candidate") or seg.get("acoustic_vector", {}).get("is_l_cut_candidate", False) or (audio_action == "spotlight_lcut")
        
        current_time = accumulated_time
        if is_lcut or audio_category == "candid_reaction":
            role_name = "Candid Banter (L-Cut)"
            vocal_tone = "Raw Unscripted Chemistry"
            cadence_note = "Leave silent in studio VO! Live camera mic dialogue takes primary spotlight on Track A2 (0dB)."
            narration_line = "[LIVE CANDID BANTER - Studio VO Pauses]"
            target_words = 0
        elif seg.get('role'):
            role_name = seg['role']
            vocal_tone = seg.get('vocal_tone', 'Warm, Intimate & Poetic')
            cadence_note = seg.get('cadence_direction', 'Spacious, natural human delivery with room for music to breathe.')
            if audio_action == "foley_texture" or audio_category == "diegetic_foley":
                cadence_note += " (Track A2 Foley texture active at -15dB; read voiceover clearly over atmospheric background)."
        elif idx == 0:
            role_name = "Hook Detail"
            vocal_tone = "Intimate, Curious & Warm"
            cadence_note = "Immediate hook under 2.0s. Draws the viewer into the texture or craft."
        elif idx == 1:
            role_name = "Hook Scale / Context"
            vocal_tone = "Expansive & Wondering"
            cadence_note = "Gracefully expands the space right after the intimate detail."
        elif idx == total_segments - 1:
            role_name = "Seamless Loop Outro"
            vocal_tone = "Contemplative & Connecting"
            cadence_note = "Zero abrupt goodbye. Ends on an unfinished clause looping smoothly back to Cut #1."
        elif (11.0 <= current_time <= 16.0) or (total_segments >= 5 and idx == total_segments // 2):
            role_name = "Pattern Interrupt"
            vocal_tone = "Awe-Inspired & Wondering"
            cadence_note = "Natural shift in gaze or elevation (looking up), breaking visual fatigue."
        elif (idx >= total_segments - 3 and idx < total_segments - 1):
            role_name = "Hero Climax / Darshan"
            vocal_tone = "Poetic, Reverent & Majestic"
            cadence_note = "Front-loaded hero moment allowing the sacred and artistic grandeur to breathe."
        else:
            role_name = "Artisanal Journey"
            vocal_tone = "Warm, Story-Driven & Reflective"
            cadence_note = "Smooth rhythm celebrating the craftsmanship, community, and heritage."
            
        # Word budget based on ~2.3 words per second (140 wpm)
        if not is_lcut and audio_category != "candid_reaction":
            target_words = max(3, int(round(duration * 2.3)))
        visual_desc = seg.get('visual_description') or get_scene_visual_summary(basename, ai_vision)
        
        # High-retention voiceover line drafts tailored to Shorts algorithm & loop architecture
        if is_lcut or audio_category == "candid_reaction":
            narration_line = "[LIVE CANDID BANTER - Studio VO Pauses]"
        elif seg.get('suggested_voiceover'):
            narration_line = seg['suggested_voiceover']
        elif "hook detail" in role_name.lower():
            narration_line = f"Look closely at this detail..."
        elif "hook scale" in role_name.lower() or "context" in role_name.lower():
            narration_line = f"...because what seems impossible from up close completely transforms from here."
        elif "pattern" in role_name.lower() or "interrupt" in role_name.lower():
            narration_line = f"Wait—look at what happens when the light hits this exact angle."
        elif "climax" in role_name.lower() or "darshan" in role_name.lower():
            narration_line = f"And right here, in the inner sanctum, the sheer artistry takes your breath away."
        elif "loop" in role_name.lower() or "outro" in role_name.lower():
            narration_line = f"...which is the real reason everyone is obsessed with..."
        else:
            narration_line = f"Every curve and texture tells a story you won't find anywhere else."

        record_frame = int(round(accumulated_time * target_fps))
        record_tc = sec_to_smpte_timecode(accumulated_time, target_fps)
        end_tc = sec_to_smpte_timecode(accumulated_time + duration, target_fps)
        duration_frames = int(round(duration * target_fps))
        
        script_entry = {
            "sequence": idx + 1,
            "role": role_name,
            "filename": basename,
            "clip_path": clip_path,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": duration,
            "record_timecode": record_tc,
            "end_timecode": end_tc,
            "record_frame": record_frame,
            "duration_frames": duration_frames,
            "aesthetic_score": score,
            "visual_description": visual_desc,
            "vocal_tone": vocal_tone,
            "cadence_direction": cadence_note,
            "word_budget": target_words,
            "suggested_voiceover": narration_line
        }
        if seg.get("transform"):
            script_entry["transform"] = seg["transform"]
        if "pattern" in role_name.lower() or "interrupt" in role_name.lower():
            script_entry["is_pattern_interrupt"] = True
            if "transform" not in script_entry:
                script_entry["transform"] = {"scale": "1.18 1.18", "position": "0 0"}
        
        script_segments.append(script_entry)
        accumulated_time += duration
        accumulated_frames += duration_frames
        
    # Build seamless loop connection between final cut and opening cut
    first_vo = script_segments[0]["suggested_voiceover"] if script_segments else ""
    last_vo = script_segments[-1]["suggested_voiceover"] if script_segments else ""
    loop_design = {
        "closing_bridge": last_vo.rstrip("."),
        "opening_hook": first_vo.lstrip("."),
        "combined_sentence": f"{last_vo.rstrip('.')} {first_vo.lstrip('.')}".strip(),
        "instruction": "Deliver the final line without a downward terminal pitch. Keep vocal energy suspended so it connects seamlessly back to Cut #1."
    }
        
    return {
        "project_title": project_title,
        "total_segments": total_segments,
        "total_duration_sec": round(accumulated_time, 2),
        "total_duration_timecode": sec_to_smpte_timecode(accumulated_time, target_fps),
        "total_frames": accumulated_frames,
        "fps": target_fps,
        "loop_design": loop_design,
        "segments": script_segments
    }

def format_narrative_markdown(script_data):
    """
    Renders human-readable markdown formatted as a professional Voiceover Recording Sheet.
    Includes explicit YouTube Shorts retention cues and seamless loop instructions.
    """
    md = []
    md.append(f"# 🎙️ Voiceover Script & Directorial Recording Guide: {script_data['project_title']}")
    md.append(f"**Total Duration**: `{script_data['total_duration_timecode']}` ({script_data['total_duration_sec']}s) | **Target Cuts**: `{script_data['total_segments']}` | **Framerate**: `{script_data['fps']} FPS`\n")
    md.append("> **Voiceover Director's Note**: Read at a natural, unhurried pace (~130–150 words per minute).")
    md.append("> Markers with these lines are automatically populated on the DaVinci Resolve timeline (Cyan markers) for zero-guesswork recording in Fairlight.\n")
    
    loop_info = script_data.get("loop_design")
    if loop_info:
        md.append("---")
        md.append("## 🔁 The Seamless Loop Blueprint (For >100% APV & Algorithm Distribution)")
        md.append(f"- **Final Line (Cut #{script_data['total_segments']})**: *\"{loop_info['closing_bridge']}...\"*")
        md.append(f"- **Opening Hook (Cut #1)**: *\"...{loop_info['opening_hook']}\"*")
        md.append(f"- **Continuous Looped Sentence**: **\"{loop_info['combined_sentence']}\"**")
        md.append(f"> 💡 *{loop_info['instruction']}*\n")
    
    md.append("---")
    
    for seg in script_data["segments"]:
        md.append(f"### Cut #{seg['sequence']}: [{seg['role']}] {seg['filename']}")
        md.append(f"- **Timeline Position**: `{seg['record_timecode']}` $\\to$ `{seg['end_timecode']}` ({seg['duration_sec']}s, frame {seg['record_frame']})")
        md.append(f"- **Visual Context**: *{seg['visual_description']}*")
        md.append(f"- **Vocal Tone**: **{seg['vocal_tone']}** — *{seg['cadence_direction']}*")
        md.append(f"- **Target Words**: ~{seg['word_budget']} words")
        if seg.get("is_pattern_interrupt"):
            md.append(f"- **Attention Reset**: ⚡ *Pattern Interrupt with 1.18x Scale Punch & Visual Reset*")
        
        vo_line = seg.get('suggested_voiceover', '')
        if "[LIVE CANDID BANTER" in vo_line:
            md.append(f"\n> 🎙️ **LIVE BANTER SPOTLIGHT (L-Cut - Track A2 @ 0dB)**:")
            md.append(f"> *[DO NOT RECORD VOICEOVER HERE: Let the camera's live couple laughter and spontaneous banter play unobstructed on Track A2]*\n")
        else:
            md.append(f"\n> 🗣️ **VOICEOVER LINE**:")
            md.append(f"> \"{vo_line}\"\n")
        md.append("---")
        
    return "\n".join(md)

def generate_social_publishing_package(script_data, output_dir, project_title=None):
    """
    Generates youtube_social_package.md in project archive: Complete publishing suite engineered
    for maximum YouTube Shorts Feed distribution, high CTR, and viewer engagement.
    """
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, "youtube_social_package.md")
    
    title = project_title or script_data.get("project_title", "Durga Puja 2026")
    clean_title = title.replace('_', ' ').replace('-', ' ').title()
    
    loop_info = script_data.get("loop_design", {})
    loop_sentence = loop_info.get("combined_sentence", "")
    
    content = f"""# 🚀 YouTube Shorts & Social Publishing Suite: {clean_title}

> **Algorithmic Objective**: Achieve **>70% Stayed to Watch** in the first 2 seconds and **>75% Average Percentage Viewed (APV)** via the Split Hook and Seamless Infinite Loop.

---

## 🎯 1. High-CTR YouTube Shorts Titles (Under 60 Characters)

Pick one title based on your primary audience positioning:

* **Option 1 (Curiosity & Shock Hook)**:
  `Why Everyone in Kolkata is Rushing to See This 🪷 #Shorts`
* **Option 2 (Material & Craft Innovation Hook)**:
  `You Won't Believe What This Pandal is Made Of! 😱 #DurgaPuja2026`
* **Option 3 (Visual Reverence & Grandeur Hook)**:
  `The Most Unreal Maa Durga Idol in Bengal! ✨ #shorts`

> ⚠️ **First Frame Rule (Shorts Feed Life-or-Death)**:
> Whichever title you pick, **Frame 1 (00:00:00) MUST visually confirm that exact promise**. If the title mentions the materials, show the macro detail on Frame 1. Never open on crowd tarps, security barriers, or generic signboards!

---

## 🔁 2. The Seamless Infinite Loop Architecture

When uploaded to YouTube Shorts, this video is rhythmically engineered to loop without a perceptible seam:

* **Final Spoken Line**: *"{loop_info.get('closing_bridge', '')}..."*
* **Opening Spoken Line**: *"...{loop_info.get('opening_hook', '')}"*
* **Continuous Loop Audition**:
  > *"{loop_sentence}"*

---

## 📝 3. YouTube Shorts Description (Ready to Copy-Paste)

```markdown
Experience the breathtaking artistry of {clean_title} during Durga Puja 2026! From microscopic handcrafted textures to the magnificent divine sanctum, discover how Bengal's master artisans transformed simple raw materials into an architectural masterpiece.

📍 Location: Kolkata, West Bengal
🎨 Theme / Concept: Handcrafted Devotion & Sustainable Artistry
⏱️ Duration: {script_data.get('total_duration_sec', 30.0)}s @ {script_data.get('fps', 60.0)} FPS (Mastered in DaVinci Resolve)

#DurgaPuja2026 #KolkataDurgaPuja #PandalHoppers #DurgaPujaKolkata #BengalArt #IndianCulture #IncredibleIndia #Shorts #YouTubeShorts #TrendingShorts #Reels
```

---

## 🏷️ 4. YouTube Studio SEO Tags (1-Click Paste)

Paste these comma-separated tags into **YouTube Studio > Details > Show More > Tags**:

```text
durga puja 2026, kolkata durga puja, {clean_title.lower()}, durga puja pandal, best durga puja pandals in kolkata, kolkata durga puja 2026 shorts, maa durga idol, durga puja theme pandal, kolkata vlog, durga puja parikrama, travel kolkata, indian festivals, puja shorts, viral shorts
```

---

## 📸 5. Instagram Reels Caption & Hashtags

```text
The craftsmanship that left all of Kolkata speechless this year ✨🪷 

From the micro-sculptural details to the grand sanctum sanctorum, {clean_title} is a testament to the unmatched vision of Bengal’s artisans. 

Have you visited this pandal yet? Drop your favorite moment below! 👇

.
.
.
#DurgaPuja2026 #KolkataPuja #DurgaPujaPandal #PandalHopping #KolkataDiaries #IncredibleIndia #BengalCraft #DurgaThakur #ReelsIndia #ExplorePage #ViralReels
```

---

## 💬 6. Pinned Engagement Comment (Triggers Algorithmic Comments)

Paste and pin this comment immediately after publishing:

> *"Which detail caught your eye the most—the intricate outer textures or the divine expression of the Maa Durga idol? Let us know in the comments below! 👇✨"*

---

## 🎵 7. Monetization & Audio Upload Strategy (100% Ad-Revenue Safe)

> ⚠️ **YouTube Partner Program (YPP) Safety Rule**:
> Never burn copyrighted pop music directly into the video file in DaVinci Resolve. It risks Content ID claims that strip monetization.
>
> **Best Practice for 10M Views & Full Monetization**:
> 1. Export the reel from DaVinci Resolve with **Human Voiceover (A1) + Ambient/Foley (A2)** only.
> 2. When uploading in the YouTube Shorts mobile app:
>    - Tap **Add Sound** at the top.
>    - Select a trending instrumental or festive track.
>    - Adjust volume: set **Added sound to 10%–15%** and **Original sound to 100%**.
>    - **Result**: The video benefits from YouTube's trending audio algorithm, avoids copyright strikes, and is 100% monetized under the Shorts Creator Pool!
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    return out_path

def save_narrative_assets(script_data, output_dir):
    """
    Saves narrative_script.md, narrative_script.json, and youtube_social_package.md inside output_dir.
    """
    os.makedirs(output_dir, exist_ok=True)
    md_path = os.path.join(output_dir, "narrative_script.md")
    json_path = os.path.join(output_dir, "narrative_script.json")
    
    md_content = format_narrative_markdown(script_data)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(script_data, f, indent=2)
        
    social_path = generate_social_publishing_package(script_data, output_dir, project_title=script_data.get("project_title"))
        
    return md_path, json_path, social_path

def audit_broll_coverage(script_data, manifest_data_or_path, output_dir=None):
    """
    Stage 3 AI Visual Coverage & B-Roll Gap Audit:
    Cross-references script scene beats against keyframe_manifest.json.
    Flags missing shots, inadequate clip durations, or low candidate B-roll options.
    Outputs a structured dict and formatted Markdown report.
    """
    if isinstance(manifest_data_or_path, str):
        if os.path.exists(manifest_data_or_path):
            with open(manifest_data_or_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        else:
            manifest = {}
    elif isinstance(manifest_data_or_path, dict):
        manifest = manifest_data_or_path
    else:
        manifest = {}

    clips = manifest.get("clips", [])
    clip_map = {}
    for c in clips:
        bname = os.path.basename(c.get("basename") or c.get("filename") or "")
        if bname:
            clip_map[bname] = c

    segments = script_data.get("segments", [])
    report_items = []
    total_scenes = len(segments)
    scenes_with_gaps = 0
    scenes_well_covered = 0

    for idx, seg in enumerate(segments, 1):
        seq = seg.get("sequence", idx)
        role = seg.get("role", f"Scene {seq}")
        target_dur = float(seg.get("duration_sec", 2.5))
        clip_name = os.path.basename(seg.get("clip_path") or seg.get("filename", ""))
        vo_line = seg.get("suggested_voiceover", "")

        matched_clip = clip_map.get(clip_name)
        status = "OK"
        warnings = []
        recommendations = []

        if not matched_clip:
            status = "CRITICAL GAP"
            warnings.append(f"Assigned clip '{clip_name}' not found in manifest.")
            recommendations.append("Assign a verified clip from _EDITING_SUITE or adjust sequence.")
        else:
            actual_dur = float(matched_clip.get("duration_sec") or matched_clip.get("duration", 0.0))
            if actual_dur < target_dur:
                status = "WARNING"
                warnings.append(f"Clip duration ({actual_dur:.1f}s) is shorter than target scene duration ({target_dur:.1f}s).")
                recommendations.append(f"Trim voiceover line by ~{int((target_dur - actual_dur)*2.2)} words or split scene.")

            # Search alternative candidate b-roll clips matching keywords or location
            vo_words = set(w.lower().strip(".,!?:") for w in vo_line.split() if len(w) > 3)
            matching_broll = []
            for other_name, other_clip in clip_map.items():
                if other_name == clip_name:
                    continue
                other_text = f"{other_name} {other_clip.get('device_type', '')}".lower()
                if any(w in other_text for w in vo_words):
                    matching_broll.append(other_name)

            if len(matching_broll) == 0:
                if status == "OK":
                    status = "LOW COVERAGE"
                warnings.append("Zero alternative B-roll cutaway clips identified for this topic.")
                recommendations.append("Ensure primary shot has sufficient visual movement or add ambient cutaway.")
            else:
                recommendations.append(f"Alternative B-roll options available: {', '.join(matching_broll[:3])}")

        if status in ("CRITICAL GAP", "WARNING", "LOW COVERAGE"):
            scenes_with_gaps += 1
        else:
            scenes_well_covered += 1

        report_items.append({
            "sequence": seq,
            "role": role,
            "clip_name": clip_name,
            "target_duration": target_dur,
            "status": status,
            "warnings": warnings,
            "recommendations": recommendations,
            "voiceover_preview": vo_line[:60] + ("..." if len(vo_line) > 60 else "")
        })

    coverage_score = round((scenes_well_covered / max(1, total_scenes)) * 100, 1)

    # Generate Markdown
    md = [
        "# 🎬 AI Visual Coverage & B-Roll Gap Audit Report",
        f"**Project**: {script_data.get('project_title', 'Video Project')}",
        f"**Total Script Scenes**: {total_scenes} | **Coverage Score**: {coverage_score}% ({scenes_well_covered}/{total_scenes} fully covered)\n",
        "| Seq | Scene Role | Assigned Clip | Target Dur | Status | Alerts & Recommendations |",
        "|---|---|---|---|---|---|"
    ]

    for item in report_items:
        status_badge = "🟢 OK" if item['status'] == "OK" else ("🔴 CRITICAL" if item['status'] == "CRITICAL GAP" else "🟡 " + item['status'])
        alerts = " ".join(item['warnings']) + " " + " ".join(item['recommendations'])
        alerts = alerts.replace('|', '/')
        md.append(f"| #{item['sequence']} | {item['role']} | `{item['clip_name']}` | {item['target_duration']}s | {status_badge} | {alerts} |")

    md.append("\n---\n")
    if scenes_with_gaps > 0:
        md.append(f"> ⚠️ **Directorial Directive**: Address {scenes_with_gaps} coverage gaps before entering DaVinci Resolve.")
    else:
        md.append("> ✅ **Directorial Directive**: 100% visual coverage verified. Safe to proceed to Stage 4 & 5 assembly.")

    md_text = "\n".join(md)

    report_path = None
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        report_path = os.path.join(output_dir, "broll_coverage_audit.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(md_text)

    return {
        "coverage_score": coverage_score,
        "total_scenes": total_scenes,
        "scenes_with_gaps": scenes_with_gaps,
        "scenes_well_covered": scenes_well_covered,
        "items": report_items,
        "report_markdown": md_text,
        "report_path": report_path
    }

