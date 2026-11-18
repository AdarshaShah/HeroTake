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

def generate_social_publishing_package(script_data, output_dir, project_title=None, channel="disha"):
    """
    Phase 4: Publishing Suite Generator (Executed Freshly upon "Publish" Command).
    Generates youtube_social_package.md from the final locked cut for creator review:
    - 3 Tested High-CTR YouTube Shorts Titles
    - Channel-Specific YouTube Description with Timestamps & Technical Credits
    - YouTube Studio SEO Tags
    - Instagram Reels Hook Caption & Cover Frame Offset
    - Pinned Engagement Comment
    """
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, "youtube_social_package.md")
    
    title = project_title or script_data.get("project_title", "Cinematic Reel")
    clean_title = title.replace('_', ' ').replace('-', ' ').title()
    total_dur = script_data.get('total_duration_sec', 26.5)
    fps = script_data.get('fps', 60.0)
    
    loop_info = script_data.get("loop_design", {})
    loop_sentence = loop_info.get("combined_sentence", "")
    
    channel_key = (channel or "disha").lower()
    
    if "chop" in channel_key:
        # Chop Chop Ready Configuration
        titles = [
            f"The 15-Minute {clean_title} You Need Tonight! 🍳 #Shorts",
            f"One Pot, Zero Flop: {clean_title} Masterclass 🔥 #FoodShorts",
            f"Stop Ordering Takeout! Make This {clean_title} Instead 🤤 #shorts"
        ]
        desc = f"""One pot. 15 minutes. Pure flavor, zero sink chaos! 

Master the ultimate {clean_title} with this crisp single-pot recipe. Sizzling aromatics, perfectly locked flavor, and zero dirty bowls.

⏱️ Cook Time: 15 Minutes
🥘 Pan Type: Heavy-Bottom Cast Iron / Non-stick Skillet
🎥 Mastered: DaVinci Resolve Studio (1080x1920 @ {fps:.0f} FPS)

#ChopChopReady #OnePotMeal #QuickRecipes #EasyDinner #FoodHacks #Shorts #CookingShorts #Reels"""
        tags = f"{clean_title.lower()}, one pot meal, 15 minute recipe, quick dinner, easy recipes, cooking shorts, food shorts, chop chop ready, viral recipes"
        ig_caption = f"""One pot. 15 minutes. Dinner is officially solved! 🍳🔥

Save this {clean_title} for your next busy weekday dinner. Crispy on the edges, juicy in the center, and pure flavor from start to finish.

Drop a 🍳 if you want the exact ingredient breakdown below! 👇

.
.
#ChopChopReady #OnePotDinner #QuickMeals #EasyRecipes #FoodShorts #HomeCooking #DinnerIdeas #FoodReels"""
        pinned_comment = f"What is your go-to comfort meal after a long workday? Let us know in the comments below! 👇🍳"
        cover_ms = 1200
    else:
        # Disha Mil Hi Gayi Configuration
        titles = [
            f"Why You Need to Visit {clean_title} Right Now! 🚗✨ #Shorts",
            f"We Took Our Kia Sonet to {clean_title}... and Found This! 🏔️ #RoadTrip",
            f"The Real Secret of {clean_title} Nobody Talks About! 😱 #shorts"
        ]
        desc = f"""Finding our direction, one journey at a time! 

Join Adarsha & Divya ("Disha") as we take our Kia Sonet on another Friday evening corporate escape to explore the real beauty, honest struggles, and breathtaking sights of {clean_title}.

📍 Destination: {clean_title}
🚗 Vehicle: Kia Sonet HTX 1.0 Turbo 7-DCT
⏱️ Duration: {total_dur:.1f}s @ {fps:.0f} FPS (10-bit Rec.2020 / Kodak 2383 Grade)

#DishaMilHiGayi #RoadTripIndia #CoupleTravel #TravelShorts #KiaSonet #IncredibleIndia #Shorts #YouTubeShorts #TravelVlog #Reels"""
        tags = f"{clean_title.lower()}, disha mil hi gayi, adarsha divya, road trip india, kia sonet travel, travel vlog, couple travel, weekend escape, travel shorts, youtube shorts, viral travel"
        ig_caption = f"""Log kehte hain raste bhatakne se darna chahiye... lekin jab humsafar sahi ho, toh Disha mil hi jaati hai! ✨🚗

Our latest road trip adventure to {clean_title} is finally here. Real moments, roadside kulhad chai, and memories that make corporate weekdays completely worth it.

Save this route for your next weekend escape! Which destination should we head to next? Drop your recommendation below! 👇

.
.
#DishaMilHiGayi #CoupleTravel #RoadTripIndia #KiaSonet #TravelDiaries #WeekendGetaway #IncredibleIndia #TravelReels #ExplorePage"""
        pinned_comment = f"What is your dream road trip destination in India? Drop your recommendations and we might just drive there next! 👇🚗✨"
        cover_ms = 1800

    content = f"""# 🚀 Phase 4: Social Publishing Suite — {clean_title}

> **Channel**: `@{channel_key}` | **Locked Runtime**: {total_dur:.1f}s @ {fps:.0f} FPS  
> **Review Gate**: Creator must review title options, description, and hashtags below, provide feedback, and confirm before live upload.

---

## 🎯 1. High-CTR Title Options (Choose One)

* **Option 1 (Curiosity & Discovery)**:
  `{titles[0]}`
* **Option 2 (Authentic Journey & Vehicle Anchor)**:
  `{titles[1]}`
* **Option 3 (Shock / Cognitive Dissonance)**:
  `{titles[2]}`

> ⚠️ **First Frame Rule**: Frame 1 (00:00:00) must visually confirm the exact promise of the selected title.

---

## 🔁 2. Infinite Loop Verification

* **Final Closing Bridge**: *"{loop_info.get('closing_bridge', '')}..."*
* **Opening Hook**: *"...{loop_info.get('opening_hook', '')}"*
* **Auditioned Seamless Sentence**:
  > *"{loop_sentence}"*

---

## 📝 3. YouTube Shorts Description (Ready for Upload)

```markdown
{desc}
```

---

## 🏷️ 4. YouTube Studio SEO Tags

```text
{tags}
```

---

## 📸 5. Instagram Reels Package

* **Recommended Cover Frame**: `{cover_ms} ms` (Frame where visual payoff is fully revealed)
* **Share to Feed**: `True`
* **Caption & Hashtags**:

```text
{ig_caption}
```

---

## 💬 6. Pinned Engagement Comment

> *"{pinned_comment}"*
"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    return out_path

def ensure_preview_clips(segments, output_dir):
    """
    Generates fast, browser-compatible trimmed .mp4 video preview clips
    and a concatenated full sequence preview in output_dir/previews/
    so the creator can actively playback shots and the full reel directly in the dashboard.
    """
    if not segments:
        return None
    previews_dir = os.path.join(output_dir, "previews")
    os.makedirs(previews_dir, exist_ok=True)
    concat_list_path = os.path.join(previews_dir, "concat_list.txt")

    try:
        from .config import FFMPEG_PATH
    except ImportError:
        try:
            from herotake.config import FFMPEG_PATH
        except Exception:
            FFMPEG_PATH = None

    import shutil
    import subprocess
    ffmpeg_bin = FFMPEG_PATH if (FFMPEG_PATH and os.path.exists(FFMPEG_PATH)) else (shutil.which("ffmpeg") or "ffmpeg")

    needed = False
    for idx, seg in enumerate(segments):
        seq = seg.get("sequence", idx + 1)
        out_clip = os.path.join(previews_dir, f"cut_{seq:02d}.mp4")
        if not os.path.exists(out_clip):
            needed = True
            break

    full_reel = os.path.join(previews_dir, "full_preview_reel.mp4")
    if not os.path.exists(full_reel):
        needed = True

    if not needed:
        return previews_dir

    valid_clips = []
    with open(concat_list_path, "w", encoding="utf-8") as cf:
        for idx, seg in enumerate(segments):
            seq = seg.get("sequence", idx + 1)
            src = seg.get("clip_path")
            if not src or not os.path.exists(src):
                continue
            st = float(seg.get("start_sec", 0.0))
            dur = float(seg.get("duration_sec", 2.0))
            out_clip = os.path.join(previews_dir, f"cut_{seq:02d}.mp4")

            if not os.path.exists(out_clip):
                cmd = [
                    ffmpeg_bin, "-y", "-v", "error",
                    "-ss", str(st), "-t", str(dur),
                    "-i", src,
                    "-vf", "scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    out_clip
                ]
                try:
                    subprocess.run(cmd, check=True)
                except Exception:
                    continue
            cf.write(f"file 'cut_{seq:02d}.mp4'\n")
            valid_clips.append(out_clip)

    if valid_clips and os.path.exists(concat_list_path):
        concat_cmd = [
            ffmpeg_bin, "-y", "-v", "error",
            "-f", "concat", "-safe", "0",
            "-i", concat_list_path,
            "-c", "copy",
            full_reel
        ]
        try:
            subprocess.run(concat_cmd, check=True)
        except Exception:
            pass

    return previews_dir

def generate_storyboard_dashboard(data, output_dir, project_title=None, channel="disha", fps=60.0):
    """
    Breakpoint 1 Interactive Storyboard Dashboard:
    - Phase 1A (Clip Selection Mode): Called on selected clips BEFORE voiceover script generation
      so the creator visually verifies and approves clips, timings, and alternates first.
    - Phase 1B (Teleprompter Mode): Called on script_data AFTER voiceover script generation
      so the voiceover script is 100% in sync with confirmed clips, ready for teleprompter recording.
    """
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, "storyboard_dashboard.html")
    
    if isinstance(data, list):
        segments = data
        title = project_title or "HeroTake Cinematic Cut"
        total_dur = round(sum(s.get("duration_sec", 2.0) for s in segments), 2)
        loop_info = {}
        is_clip_selection = True
    elif isinstance(data, dict):
        segments = data.get("segments", [])
        title = data.get("project_title", project_title or "HeroTake Cinematic Cut")
        total_dur = round(data.get("total_duration_sec", sum(s.get("duration_sec", 2.0) for s in segments)), 2)
        loop_info = data.get("loop_design", {})
        fps = data.get("fps", fps)
        is_clip_selection = not any(s.get("suggested_voiceover") for s in segments)
    else:
        segments = []
        title = project_title or "HeroTake Cinematic Cut"
        total_dur = 0.0
        loop_info = {}
        is_clip_selection = True

    clean_title = title.replace('_', ' ').replace('-', ' ').title()
    total_beats = len(segments)
    loop_sentence = loop_info.get("combined_sentence", "")
    
    # Ensure browser-compatible playback preview clips are available in output_dir/previews/
    try:
        ensure_preview_clips(segments, output_dir)
    except Exception as e:
        print(f"[WARN] Failed to generate browser preview clips: {e}")

    barcode_blocks_html = []
    cards_html = []
    
    for idx, seg in enumerate(segments):
        seq = seg.get("sequence", idx + 1)
        role = seg.get("role", f"Beat {seq}")
        fname = seg.get("filename") or os.path.basename(seg.get("clip_path", f"Clip_{seq}.mp4"))
        dur = round(seg.get("duration_sec", 2.0), 2)
        st_sec = seg.get("start_sec", 0.0)
        et_sec = seg.get("end_sec", st_sec + dur)
        st_tc = seg.get("record_timecode") or sec_to_smpte_timecode(st_sec, fps)
        et_tc = seg.get("end_timecode") or sec_to_smpte_timecode(et_sec, fps)
        score = float(seg.get("aesthetic_score", 85.0))
        vis_desc = seg.get("visual_description") or get_scene_visual_summary(fname, ai_vision=seg.get("ai_vision"))
        vo_line = seg.get("suggested_voiceover", "")
        vocal_tone = seg.get("vocal_tone", "Warm & Engaging")
        cadence = seg.get("cadence_direction", "Natural spoken delivery")
        is_pi = seg.get("is_pattern_interrupt", False) or "pattern" in role.lower()
        alternates = seg.get("alternates", [])
        
        audio_action = seg.get("audio_action", "ambient")
        audio_cat = seg.get("audio_category", "")
        is_lcut = seg.get("is_l_cut_candidate", False) or (audio_action == "spotlight_lcut")
        
        if is_lcut or audio_cat == "candid_reaction":
            audio_badge = '<span class="audio-badge lcut">🎙️ CANDID BANTER (0dB)</span>'
        elif audio_action == "foley_texture" or "foley" in audio_cat:
            audio_badge = '<span class="audio-badge foley">🍃 FOLEY (-15dB)</span>'
        else:
            audio_badge = '<span class="audio-badge mute">🔇 CAMERA MUTED</span>'
            
        pct_width = max(3.0, (dur / max(1.0, total_dur)) * 100.0)
        
        role_lower = role.lower()
        if "hook" in role_lower:
            block_color = "#00E5FF"
            badge_color = "border-cyan-500/50 text-cyan-400 bg-cyan-950/30"
        elif "climax" in role_lower or "hero" in role_lower:
            block_color = "#EF4444"
            badge_color = "border-red-500/50 text-red-400 bg-red-950/30"
        elif "loop" in role_lower or "outro" in role_lower:
            block_color = "#A855F7"
            badge_color = "border-purple-500/50 text-purple-400 bg-purple-950/30"
        elif is_pi:
            block_color = "#F59E0B"
            badge_color = "border-amber-500/50 text-amber-400 bg-amber-950/30"
        else:
            block_color = "#3B82F6"
            badge_color = "border-blue-500/50 text-blue-400 bg-blue-950/30"
            
        barcode_blocks_html.append(f"""
        <div class="barcode-block" style="width: {pct_width:.1f}%; background-color: {block_color};" 
             title="B{seq:02d}: {role} ({dur}s)">
             <span class="barcode-label">B{seq:02d}</span>
        </div>
        """)
        
        is_live_banter = "[LIVE CANDID BANTER" in vo_line
        
        if is_clip_selection or not vo_line:
            script_pane_html = f"""
            <div class="script-pane">
              <div class="section-label-row">
                <span class="section-label">🗣️ SAYS / VOICEOVER PROMPTER</span>
                <span class="tone-pill status-pending">⏳ Script Pending Clip Confirmation</span>
              </div>
              <div class="teleprompter-box script-pending">
                <div class="pending-inner">
                  <span class="pending-icon">⏳</span>
                  <div class="pending-content">
                    <div class="pending-title">Voiceover narration will be synthesized once this visual cut is confirmed</div>
                    <div class="pending-sub">Pacing Target: ~{int(max(1, dur * 2.8))} words @ {dur:.1f}s ({role})</div>
                  </div>
                </div>
              </div>
            </div>
            """
        else:
            script_pane_html = f"""
            <div class="script-pane">
              <div class="section-label-row">
                <span class="section-label">🗣️ SAYS / VOICEOVER PROMPTER</span>
                <span class="tone-pill">{vocal_tone} &bull; {cadence}</span>
              </div>
              <div class="teleprompter-box {'banter-spotlight' if is_live_banter else ''}">
                {vo_line}
              </div>
            </div>
            """

        alternates_html = ""
        if alternates and isinstance(alternates, list):
            alt_rows = []
            for a in alternates[:2]:
                afname = a.get("filename", "Alt_Clip")
                ascore = a.get("aesthetic_score", 80)
                adur = a.get("duration_sec", dur)
                alt_rows.append(f'<div class="alt-row"><span class="alt-file">{afname}</span><span class="alt-score">★ {ascore:.0f}</span><span class="alt-dur">{adur:.1f}s</span></div>')
            alternates_html = f"""
            <div class="alternates-box">
              <div class="alternates-header">🔄 Candidate Alternate Takes:</div>
              <div class="alternates-list">
                {''.join(alt_rows)}
              </div>
            </div>
            """

        preview_rel = f"previews/cut_{seq:02d}.mp4"
        preview_abs = os.path.join(output_dir, preview_rel)
        if os.path.exists(preview_abs):
            visual_media_html = f"""
            <div class="video-preview-container">
              <video src="{preview_rel}" controls loop playsinline preload="metadata" class="beat-video-player"></video>
              <div class="video-badge-overlay">{dur}s &bull; Cut #{seq:02d}</div>
            </div>
            """
        else:
            visual_media_html = f"""
            <div class="slate-thumbnail">
              <div class="slate-inner">
                <div class="slate-title">{fname}</div>
                <div class="slate-meta">{dur}s &bull; {score:.0f}/100 Aesthetic</div>
              </div>
            </div>
            """

        cards_html.append(f"""
        <div class="beat-card" id="card-{seq}" data-seq="{seq}" data-role="{role}" data-file="{fname}" data-dur="{dur}">
          <div class="card-header">
            <div class="header-left">
              <span class="beat-pill {badge_color}">B{seq:02d}</span>
              <span class="beat-role">{role}</span>
              {('<span class="pi-badge">⚡ PATTERN INTERRUPT</span>' if is_pi else '')}
              {audio_badge}
            </div>
            <div class="header-right">
              <span class="timecode-badge">{st_tc} &rarr; {et_tc} ({dur}s)</span>
              <span class="score-badge">&starf; {score:.0f}</span>
            </div>
          </div>
          
          <div class="card-body">
            <div class="visual-pane">
              {visual_media_html}
              <div class="visual-desc">
                <div class="section-label">🎬 ON SCREEN</div>
                <div class="desc-text">{vis_desc}</div>
              </div>
              {alternates_html}
            </div>
            
            {script_pane_html}
          </div>
          
          <div class="card-controls">
            <div class="action-buttons">
              <button class="btn btn-approve" onclick="toggleApprove({seq})">
                <span class="btn-icon">✓</span> {'Approve Clip' if is_clip_selection else 'Approve Beat'}
              </button>
              <button class="btn btn-reject" onclick="toggleReject({seq})">
                <span class="btn-icon">✕</span> {'Request Alternate / Trim' if is_clip_selection else 'Request Script Fix'}
              </button>
            </div>
            <div class="feedback-drawer" id="drawer-{seq}" style="display: none;">
              <div class="feedback-header">Director Note for Cut #{seq}:</div>
              <div class="quick-tags">
                <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Cut pacing too slow (trim 0.4s)')">⚡ Cut faster</button>
                <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Swap with alternate take')">⇄ Swap take</button>
                <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Audio mismatch / needs louder foley')">🔊 Louder Foley</button>
                <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Protect face safe-zone from overlay')">👤 Protect face</button>
              </div>
              <textarea id="note-{seq}" class="feedback-input" placeholder="Type specific directorial critique (reason + fix)..."></textarea>
            </div>
          </div>
        </div>
        """)
        
    phase_badge = "🎬 Phase 1A: Clip Selection" if is_clip_selection else "🎙️ Phase 1B: Teleprompter"
    
    if is_clip_selection:
        phase_banner = """
        <div class="phase-banner clip-phase">
          <span class="banner-icon">🎬</span>
          <div class="banner-text">
            <strong>PHASE 1A: VISUAL CLIP SELECTION REVIEW</strong> &mdash; 
            Verify and approve your visual shots below. The voiceover script will be synthesized to match these confirmed clips.
          </div>
        </div>
        """
    else:
        phase_banner = """
        <div class="phase-banner prompter-phase">
          <span class="banner-icon">🎙️</span>
          <div class="banner-text">
            <strong>PHASE 1B: SYNCHRONIZED TELEPROMPTER READY</strong> &mdash; 
            Voiceover script is locked and 100% in sync with approved clips. Read along during recording.
          </div>
        </div>
        """

    loop_banner_html = ""
    if loop_sentence:
        loop_banner_html = f"""
        <div class="loop-banner">
          <div class="loop-banner-title">🔁 Seamless Infinite Loop Architecture</div>
          <div class="loop-banner-text">"{loop_sentence}"</div>
        </div>
        """

    full_reel_rel = "previews/full_preview_reel.mp4"
    full_reel_abs = os.path.join(output_dir, full_reel_rel)
    full_reel_hero_html = ""
    if os.path.exists(full_reel_abs):
        full_reel_hero_html = f"""
        <div class="full-reel-hero">
          <div class="full-reel-header">
            <span class="full-reel-title">🎬 Full Master Cut Preview ({total_dur:.1f}s Sequence)</span>
            <span class="full-reel-sub">Vertical 9:16 &bull; {total_beats} Shots Assembled &bull; Press Play to Watch Full Cut</span>
          </div>
          <div class="full-reel-player-box">
            <video src="{full_reel_rel}" controls loop playsinline preload="auto" class="hero-video-player"></video>
          </div>
        </div>
        """

    confirm_btn_html = '<button class="btn-confirm-clips" onclick="confirmClipsAction()">✨ Lock Clips & Synthesize Script ▶</button>' if is_clip_selection else ''

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>HeroTake Storyboard: {clean_title}</title>
  <style>
    :root {{
      --bg-dark: #0b0d13;
      --card-bg: #141721;
      --card-border: #232938;
      --text-main: #f1f5f9;
      --text-muted: #94a3b8;
      --accent: #3b82f6;
      --cyan: #00E5FF;
      --gold: #FFC700;
      --green: #10B981;
      --red: #EF4444;
      --purple: #A855F7;
      --amber: #F59E0B;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg-dark);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: var(--text-main);
      padding-bottom: 90px;
      line-height: 1.5;
    }}
    .dashboard-header {{
      background: linear-gradient(180deg, #181d2c 0%, #10141f 100%);
      border-bottom: 1px solid var(--card-border);
      padding: 24px 32px 18px 32px;
      position: sticky;
      top: 0;
      z-index: 100;
      backdrop-filter: blur(12px);
    }}
    .header-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
    }}
    .title-group {{ display: flex; align-items: baseline; gap: 14px; }}
    .project-title {{ font-size: 24px; font-weight: 800; color: #fff; letter-spacing: -0.5px; }}
    .channel-badge {{
      background: rgba(255, 199, 0, 0.12);
      color: var(--gold);
      border: 1px solid rgba(255, 199, 0, 0.3);
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
    }}
    .channel-badge.clip-phase {{
      background: rgba(0, 229, 255, 0.12);
      color: var(--cyan);
      border-color: rgba(0, 229, 255, 0.35);
    }}
    .meta-pills {{ display: flex; gap: 8px; font-size: 13px; color: var(--text-muted); }}
    .meta-pill {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      padding: 4px 10px;
      border-radius: 6px;
    }}
    .barcode-container {{
      background: #090a0f;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 8px 12px;
    }}
    .barcode-title {{
      font-size: 11px;
      font-weight: 700;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.8px;
      margin-bottom: 6px;
      display: flex;
      justify-content: space-between;
    }}
    .barcode-track {{
      display: flex;
      height: 28px;
      border-radius: 4px;
      overflow: hidden;
      gap: 2px;
      background: #1a1e2b;
    }}
    .barcode-block {{
      height: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: opacity 0.2s;
      cursor: pointer;
    }}
    .barcode-block:hover {{ opacity: 0.8; filter: brightness(1.2); }}
    .barcode-label {{ font-size: 10px; font-weight: 800; color: #000; text-shadow: 0 0 2px rgba(255,255,255,0.6); }}
    
    .container {{
      max-width: 1080px;
      margin: 24px auto;
      padding: 0 24px;
    }}
    
    .phase-banner {{
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 14px 18px;
      border-radius: 10px;
      margin-bottom: 20px;
      font-size: 14px;
    }}
    .phase-banner.clip-phase {{
      background: rgba(0, 229, 255, 0.08);
      border: 1px solid rgba(0, 229, 255, 0.3);
      color: #e0f2fe;
    }}
    .phase-banner.prompter-phase {{
      background: rgba(16, 185, 129, 0.08);
      border: 1px solid rgba(16, 185, 129, 0.3);
      color: #ecfdf5;
    }}
    .banner-icon {{ font-size: 20px; }}
    
    .loop-banner {{
      background: linear-gradient(90deg, rgba(168, 85, 247, 0.15) 0%, rgba(0, 229, 255, 0.15) 100%);
      border: 1px solid rgba(168, 85, 247, 0.35);
      border-radius: 12px;
      padding: 16px 20px;
      margin-bottom: 24px;
    }}
    .loop-banner-title {{ font-size: 13px; font-weight: 800; color: var(--cyan); text-transform: uppercase; margin-bottom: 4px; }}
    .loop-banner-text {{ font-size: 15px; color: #e2e8f0; font-weight: 600; font-style: italic; }}
    
    .beat-card {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      margin-bottom: 20px;
      overflow: hidden;
      transition: transform 0.15s, border-color 0.2s, box-shadow 0.2s;
    }}
    .beat-card:hover {{
      border-color: #384259;
      box-shadow: 0 8px 24px rgba(0,0,0,0.4);
    }}
    .beat-card.approved {{
      border-color: rgba(16, 185, 129, 0.6);
      box-shadow: 0 0 16px rgba(16, 185, 129, 0.15);
    }}
    .beat-card.rejected {{
      border-color: rgba(239, 68, 68, 0.6);
      box-shadow: 0 0 16px rgba(239, 68, 68, 0.15);
    }}
    
    .card-header {{
      background: #181d2a;
      padding: 14px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--card-border);
    }}
    .header-left {{ display: flex; align-items: center; gap: 10px; }}
    .beat-pill {{
      padding: 3px 8px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 800;
      border: 1px solid;
    }}
    .beat-role {{ font-weight: 700; font-size: 15px; color: #fff; }}
    .pi-badge {{
      background: rgba(245, 158, 11, 0.15);
      color: var(--amber);
      border: 1px solid rgba(245, 158, 11, 0.4);
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 10px;
      font-weight: 800;
      text-transform: uppercase;
    }}
    .audio-badge {{
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 10px;
      font-weight: 800;
      border: 1px solid;
    }}
    .audio-badge.lcut {{
      background: rgba(239, 68, 68, 0.15);
      color: #f87171;
      border-color: rgba(239, 68, 68, 0.4);
    }}
    .audio-badge.foley {{
      background: rgba(16, 185, 129, 0.15);
      color: #34d399;
      border-color: rgba(16, 185, 129, 0.4);
    }}
    .audio-badge.mute {{
      background: rgba(148, 163, 184, 0.1);
      color: #94a3b8;
      border-color: rgba(148, 163, 184, 0.3);
    }}
    
    .header-right {{ display: flex; align-items: center; gap: 10px; }}
    .timecode-badge {{
      font-family: ui-monospace, monospace;
      font-size: 12px;
      background: #0d1017;
      padding: 4px 8px;
      border-radius: 4px;
      color: #cbd5e1;
      border: 1px solid #1f2533;
    }}
    .score-badge {{
      font-size: 12px;
      font-weight: 700;
      color: var(--gold);
      background: rgba(255, 199, 0, 0.1);
      padding: 4px 8px;
      border-radius: 4px;
      border: 1px solid rgba(255, 199, 0, 0.25);
    }}
    
    .card-body {{
      display: grid;
      grid-template-columns: 320px 1fr;
      gap: 20px;
      padding: 18px 20px;
    }}
    @media (max-width: 820px) {{
      .card-body {{ grid-template-columns: 1fr; }}
    }}
    
    .visual-pane {{ display: flex; flex-direction: column; gap: 10px; }}
    .video-preview-container {{
      position: relative;
      width: 100%;
      aspect-ratio: 9/16;
      max-height: 440px;
      background: #000;
      border-radius: 8px;
      overflow: hidden;
      border: 1px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .beat-video-player {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      background: #000;
    }}
    .video-badge-overlay {{
      position: absolute;
      top: 8px;
      right: 8px;
      background: rgba(0, 0, 0, 0.75);
      color: #fff;
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 4px;
      backdrop-filter: blur(4px);
      pointer-events: none;
      border: 1px solid rgba(255, 255, 255, 0.15);
    }}
    .full-reel-hero {{
      background: linear-gradient(135deg, rgba(20, 24, 35, 0.95) 0%, rgba(11, 13, 19, 0.98) 100%);
      border: 1px solid rgba(0, 229, 255, 0.35);
      border-radius: 14px;
      padding: 20px;
      margin-bottom: 24px;
      box-shadow: 0 10px 30px rgba(0, 229, 255, 0.08);
    }}
    .full-reel-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .full-reel-title {{
      font-size: 16px;
      font-weight: 800;
      color: var(--cyan);
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .full-reel-sub {{
      font-size: 13px;
      color: var(--text-muted);
    }}
    .full-reel-player-box {{
      width: 100%;
      max-width: 360px;
      margin: 0 auto;
      aspect-ratio: 9/16;
      background: #000;
      border-radius: 10px;
      overflow: hidden;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.6);
      border: 1px solid #232938;
    }}
    .hero-video-player {{
      width: 100%;
      height: 100%;
      object-fit: contain;
    }}
    .slate-thumbnail {{
      background: #07090d;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      aspect-ratio: 16/9;
      display: flex;
      align-items: center;
      justify-content: center;
      position: relative;
    }}
    .slate-inner {{ text-align: center; padding: 12px; }}
    .slate-title {{ font-size: 13px; font-weight: 700; color: #fff; word-break: break-all; }}
    .slate-meta {{ font-size: 11px; color: var(--text-muted); margin-top: 4px; }}
    
    .section-label {{
      font-size: 11px;
      font-weight: 800;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.6px;
      margin-bottom: 6px;
    }}
    .desc-text {{
      font-size: 13px;
      color: #cbd5e1;
      line-height: 1.4;
    }}
    
    .alternates-box {{
      margin-top: 8px;
      background: rgba(255, 255, 255, 0.02);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 6px;
      padding: 8px 10px;
    }}
    .alternates-header {{
      font-size: 11px;
      font-weight: 700;
      color: var(--cyan);
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 4px;
    }}
    .alternates-list {{ display: flex; flex-direction: column; gap: 4px; }}
    .alt-row {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: #cbd5e1;
    }}
    .alt-file {{ font-family: monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 170px; }}
    .alt-score {{ color: var(--gold); }}
    .alt-dur {{ color: var(--text-muted); }}

    .script-pane {{ display: flex; flex-direction: column; justify-content: center; }}
    .section-label-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;
    }}
    .tone-pill {{
      font-size: 11px;
      font-weight: 700;
      color: var(--gold);
      background: rgba(255, 199, 0, 0.1);
      padding: 2px 8px;
      border-radius: 4px;
      border: 1px solid rgba(255, 199, 0, 0.25);
    }}
    .tone-pill.status-pending {{
      background: rgba(245, 158, 11, 0.15);
      color: var(--amber);
      border-color: rgba(245, 158, 11, 0.35);
    }}
    
    .teleprompter-box {{
      background: #090b10;
      border: 1px solid #1e2433;
      border-radius: 10px;
      padding: 18px 22px;
      font-size: 20px;
      font-weight: 700;
      line-height: 1.45;
      color: #ffffff;
      min-height: 90px;
      display: flex;
      align-items: center;
      letter-spacing: -0.2px;
    }}
    .teleprompter-box.banter-spotlight {{
      background: rgba(239, 68, 68, 0.08);
      border-color: rgba(239, 68, 68, 0.3);
      color: #fca5a5;
      font-style: italic;
    }}
    .teleprompter-box.script-pending {{
      background: rgba(245, 158, 11, 0.04);
      border: 1px dashed rgba(245, 158, 11, 0.35);
      color: var(--amber);
    }}
    .pending-inner {{ display: flex; align-items: center; gap: 14px; }}
    .pending-icon {{ font-size: 28px; }}
    .pending-title {{ font-size: 14px; font-weight: 700; color: #fef3c7; }}
    .pending-sub {{ font-size: 12px; color: var(--text-muted); margin-top: 3px; }}
    
    .card-controls {{
      background: #11141e;
      border-top: 1px solid var(--card-border);
      padding: 12px 20px;
    }}
    .action-buttons {{ display: flex; gap: 10px; }}
    .btn {{
      padding: 8px 16px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid transparent;
      transition: all 0.15s;
    }}
    .btn-approve {{
      background: rgba(16, 185, 129, 0.12);
      color: #34d399;
      border-color: rgba(16, 185, 129, 0.3);
    }}
    .btn-approve:hover {{ background: rgba(16, 185, 129, 0.25); }}
    .beat-card.approved .btn-approve {{
      background: var(--green);
      color: #fff;
    }}
    
    .btn-reject {{
      background: rgba(239, 68, 68, 0.12);
      color: #f87171;
      border-color: rgba(239, 68, 68, 0.3);
    }}
    .btn-reject:hover {{ background: rgba(239, 68, 68, 0.25); }}
    .beat-card.rejected .btn-reject {{
      background: var(--red);
      color: #fff;
    }}
    
    .feedback-drawer {{ margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--card-border); }}
    .feedback-header {{ font-size: 12px; font-weight: 700; color: var(--text-muted); margin-bottom: 8px; }}
    .quick-tags {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
    .tag-btn {{
      background: #1b202e;
      border: 1px solid #2d354a;
      color: #cbd5e1;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }}
    .tag-btn:hover {{ background: #262d40; border-color: var(--accent); }}
    .feedback-input {{
      width: 100%;
      background: #090b10;
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 10px 12px;
      color: #fff;
      font-size: 13px;
      font-family: inherit;
      resize: vertical;
      min-height: 54px;
    }}
    
    .sticky-footer {{
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: rgba(16, 20, 31, 0.95);
      border-top: 1px solid var(--card-border);
      padding: 14px 32px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      backdrop-filter: blur(12px);
      z-index: 100;
    }}
    .counter-group {{ display: flex; gap: 14px; font-size: 13px; font-weight: 700; }}
    .badge-approved {{ color: #34d399; }}
    .badge-rejected {{ color: #f87171; }}
    .badge-total {{ color: var(--text-muted); }}
    .export-group {{ display: flex; gap: 10px; }}
    .btn-copy {{
      background: #1e2538;
      border: 1px solid #333d59;
      color: #fff;
      padding: 8px 16px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }}
    .btn-export {{
      background: var(--accent);
      border: 1px solid transparent;
      color: #fff;
      padding: 8px 18px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }}
    .btn-confirm-clips {{
      background: linear-gradient(90deg, #00E5FF 0%, #3B82F6 100%);
      border: 1px solid transparent;
      color: #0b0d13;
      padding: 8px 20px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
    }}
  </style>
</head>
<body>

  <!-- Sticky Header -->
  <header class="dashboard-header">
    <div class="header-top">
      <div class="title-group">
        <h1 class="project-title">{clean_title}</h1>
        <span class="channel-badge {'clip-phase' if is_clip_selection else ''}">{phase_badge}</span>
      </div>
      <div class="meta-pills">
        <span class="meta-pill">⏱️ {total_dur:.1f}s Duration</span>
        <span class="meta-pill">🎬 {total_beats} Cuts</span>
        <span class="meta-pill">📱 9:16 Vertical</span>
        <span class="meta-pill">⚡ {fps:.0f} FPS</span>
      </div>
    </div>
    
    <!-- Pacing Heatmap Barcode -->
    <div class="barcode-container">
      <div class="barcode-title">
        <span>Pacing Heatmap Strip (Rhythm at a Glance)</span>
        <span>0:00.0 &rarr; {total_dur:.1f}s</span>
      </div>
      <div class="barcode-track">
        {''.join(barcode_blocks_html)}
      </div>
    </div>
  </header>

  <!-- Main Container -->
  <main class="container">
    {phase_banner}
    
    {full_reel_hero_html}

    {loop_banner_html}

    <div class="cards-grid">
      {''.join(cards_html)}
    </div>
  </main>

  <!-- Sticky Action Footer -->
  <footer class="sticky-footer">
    <div class="counter-group">
      <span class="badge-approved" id="count-approved">🟢 0 Approved</span>
      <span class="badge-rejected" id="count-rejected">🔴 0 Needs Fix</span>
      <span class="badge-total" id="count-total">Total: {total_beats} Cuts</span>
    </div>
    <div class="export-group">
      <button class="btn-copy" onclick="copyDirectorialNotes()">📋 Copy Notes for Agent</button>
      <button class="btn-export" onclick="downloadNotesJson()">💾 Download notes.json</button>
      {confirm_btn_html}
    </div>
  </footer>

  <script>
    const totalBeats = {total_beats};
    const reviews = {{}};

    function updateCounts() {{
      let app = 0, rej = 0;
      for (const k in reviews) {{
        if (reviews[k].status === 'approved') app++;
        if (reviews[k].status === 'rejected') rej++;
      }}
      document.getElementById('count-approved').innerText = `🟢 ${{app}} Approved`;
      document.getElementById('count-rejected').innerText = `🔴 ${{rej}} Needs Fix`;
    }}

    function toggleApprove(seq) {{
      const card = document.getElementById(`card-${{seq}}`);
      const drawer = document.getElementById(`drawer-${{seq}}`);
      card.classList.remove('rejected');
      card.classList.toggle('approved');
      drawer.style.display = 'none';

      if (card.classList.contains('approved')) {{
        reviews[seq] = {{ status: 'approved', note: '' }};
      }} else {{
        delete reviews[seq];
      }}
      updateCounts();
    }}

    function toggleReject(seq) {{
      const card = document.getElementById(`card-${{seq}}`);
      const drawer = document.getElementById(`drawer-${{seq}}`);
      card.classList.remove('approved');
      card.classList.toggle('rejected');

      if (card.classList.contains('rejected')) {{
        drawer.style.display = 'block';
        const note = document.getElementById(`note-${{seq}}`).value;
        reviews[seq] = {{ status: 'rejected', note: note }};
      }} else {{
        drawer.style.display = 'none';
        delete reviews[seq];
      }}
      updateCounts();
    }}

    function appendTag(seq, text) {{
      const input = document.getElementById(`note-${{seq}}`);
      if (input.value) {{
        input.value += '; ' + text;
      }} else {{
        input.value = text;
      }}
      if (!reviews[seq]) reviews[seq] = {{ status: 'rejected' }};
      reviews[seq].note = input.value;
      updateCounts();
    }}

    function collectAllReviews() {{
      for (let i = 1; i <= totalBeats; i++) {{
        const card = document.getElementById(`card-${{i}}`);
        if (!card) continue;
        if (card.classList.contains('rejected')) {{
          const noteVal = document.getElementById(`note-${{i}}`).value;
          reviews[i] = {{
            seq: i,
            role: card.getAttribute('data-role'),
            file: card.getAttribute('data-file'),
            status: 'rejected',
            feedback: noteVal
          }};
        }} else if (card.classList.contains('approved')) {{
          reviews[i] = {{
            seq: i,
            role: card.getAttribute('data-role'),
            file: card.getAttribute('data-file'),
            status: 'approved',
            feedback: ''
          }};
        }}
      }}
      return {{
        project: "{clean_title}",
        total_cuts: totalBeats,
        reviews: reviews,
        timestamp: new Date().toISOString()
      }};
    }}

    function downloadNotesJson() {{
      const payload = collectAllReviews();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'notes.json';
      a.click();
      URL.revokeObjectURL(url);
    }}

    function copyDirectorialNotes() {{
      const payload = collectAllReviews();
      let text = `Directorial Feedback for ${{payload.project}}:\n`;
      let count = 0;
      for (const k in payload.reviews) {{
        const r = payload.reviews[k];
        if (r.status === 'rejected') {{
          text += `- Beat #${{r.seq}} (${{r.role}} / ${{r.file}}): ${{r.feedback || 'Needs swap/fix'}}\n`;
          count++;
        }}
      }}
      if (count === 0) text += `All ${{totalBeats}} visual cuts approved without adjustments!`;
      navigator.clipboard.writeText(text).then(() => {{
        alert('Directorial notes copied to clipboard! Paste directly into chat with your AI Director.');
      }});
    }}

    function confirmClipsAction() {{
      downloadNotesJson();
      alert('Clips locked! notes.json downloaded.\n\nNow run:\nherotake script\n\nOr tell your AI Director: "Clips approved, generate voiceover script"');
    }}
  </script>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_content)
        
    return out_path


def save_narrative_assets(script_data, output_dir):
    """
    Saves narrative_script.md, narrative_script.json, and storyboard_dashboard.html inside output_dir.
    NOTE: youtube_social_package.md is deliberately NOT generated here to prevent premature token
    waste and out-of-sync metadata. It is generated freshly in Phase 4 (Publishing) from the final locked cut.
    """
    os.makedirs(output_dir, exist_ok=True)
    md_path = os.path.join(output_dir, "narrative_script.md")
    json_path = os.path.join(output_dir, "narrative_script.json")
    
    md_content = format_narrative_markdown(script_data)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(script_data, f, indent=2)
        
    dashboard_path = generate_storyboard_dashboard(script_data, output_dir)
        
    return md_path, json_path, dashboard_path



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

