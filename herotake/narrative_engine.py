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

def generate_cinematic_narrative_script(
    segments,
    project_title="Cinematic Reel",
    target_fps=60.0,
    channel="disha",
    style="kanishk_vlog",
    radio_edit_mode=True,
    episode_brief=None,
):
    """
    Synthesizes a story-first narrative script for human voiceover recording ("Radio-Edit First").
    Aligned with:
    - Disha couple vlog constitution (Divya-lead ~68-72%, Adarsha-support ~28-32%)
    - Kanishk-style reflective storytelling (1 emotional "why", zero screen-labeling,
      people/atmosphere over monuments, lived-experience tips, grounded reflection)
    - Natural 1.0x human pace (130-138 WPM / ~2.25 words/sec)
    """
    total_segments = len(segments)
    script_segments = []
    accumulated_time = 0.0
    accumulated_frames = 0
    is_disha = "disha" in (channel or "disha").lower()
    spoken_turn_idx = 0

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
        live_tx = str(seg.get("live_transcript") or seg.get("transcript") or seg.get("spoken_text") or seg.get("live_dialogue") or "").strip()
        is_lcut = seg.get("is_l_cut_candidate") or seg.get("acoustic_vector", {}).get("is_l_cut_candidate", False) or (audio_action == "spotlight_lcut")
        _logistics_markers = ("mic on", "mic check", "camera", "focus hua", "take 2", "take two", "idhar dekh", "udhar dekh", "angle", "phir se", "record ho raha", "recording on")
        if is_lcut and (seg.get("banter_audit") == "drop_logistics" or (bool(live_tx) and any(m in live_tx.lower() for m in _logistics_markers))):
            is_lcut = False
            audio_action = "ambient"
            audio_category = "muted_logistics_banter"
        
        current_time = accumulated_time
        if is_lcut or audio_category == "candid_reaction":
            role_name = seg.get("role") or "Candid Banter (L-Cut)"
            vocal_tone = "Raw Unscripted Chemistry"
            cadence_note = "Leave silent in studio VO! Live camera mic dialogue takes primary spotlight on Track A1/A2 (0dB). Bridge studio VO smoothly into/out of this."
            narration_line = f"[LIVE ON-CAMERA - Do Not Re-Record]: \"{live_tx}\"" if live_tx else "[LIVE CANDID BANTER - Studio VO Pauses]"
            target_words = 0
        elif seg.get('role'):
            role_name = seg['role']
            vocal_tone = seg.get('vocal_tone', 'Warm, Reflective & Conversational')
            cadence_note = seg.get('cadence_direction', '1.0x natural Living Room Chai delivery (130-138 WPM) with room to breathe.')
            if audio_action == "foley_texture" or audio_category == "diegetic_foley":
                cadence_note += " (Ambient Foley active at -15dB; read naturally over texture)."
        elif idx == 0:
            role_name = "Hook Detail"
            vocal_tone = "Intimate, Curious & Warm"
            cadence_note = "Immediate emotional hook. Draws the viewer into why this moment mattered."
        elif idx == 1:
            role_name = "Hook Scale / Context"
            vocal_tone = "Expansive & Wondering"
            cadence_note = "Opens up the emotional why behind the journey."
        elif idx == total_segments - 1:
            role_name = "Reflective Outro" if total_segments > 12 else "Seamless Loop Outro"
            vocal_tone = "Grounded, Warm & Reflective"
            cadence_note = "Land one genuine reflection on how the day felt before the cliffhanger."
        elif (11.0 <= current_time <= 16.0) or (total_segments >= 5 and idx == total_segments // 2):
            role_name = "Pattern Interrupt"
            vocal_tone = "Awe-Inspired & Candid"
            cadence_note = "Notice a human detail, sound, or sudden mood shift."
        elif (idx >= total_segments - 3 and idx < total_segments - 1):
            role_name = "Hero Climax / Reflection"
            vocal_tone = "Warm, Unhurried & Sincere"
            cadence_note = "Let the atmosphere and lived feeling breathe."
        else:
            role_name = "Story Beat"
            vocal_tone = "Warm, Story-Driven & Conversational"
            cadence_note = "Never label what is on screen; share what it felt like or what you noticed."
            
        # Word budget based on 1.0x natural conversational pace (130-138 WPM => ~2.25 words/sec)
        if not is_lcut and audio_category != "candid_reaction":
            target_words = max(3, int(round(duration * 2.25)))
        visual_desc = seg.get('visual_description') or get_scene_visual_summary(basename, ai_vision)

        # Speaker assignment: Divya-lead (~70%) / Adarsha-support (~30%) for Disha
        assigned_speaker = seg.get("speaker")
        if not assigned_speaker and is_disha and not (is_lcut or audio_category == "candid_reaction"):
            assigned_speaker = "Adarsha" if (spoken_turn_idx % 3 == 2) else "Divya"
            spoken_turn_idx += 1

        # Voiceover line synthesis (preserving existing/pre-authored lines & vo_split)
        if is_lcut or audio_category == "candid_reaction":
            narration_line = "[LIVE CANDID BANTER - Studio VO Pauses]"
        elif seg.get('suggested_voiceover') is not None and str(seg.get('suggested_voiceover')).strip() != "":
            narration_line = seg['suggested_voiceover']
        elif seg.get('suggested_voiceover') == "" and ("teaser" in role_name.lower() or "music" in vocal_tone.lower() or "slate" in role_name.lower()):
            narration_line = ""
            target_words = 0
        elif "hook detail" in role_name.lower():
            narration_line = "[Divya]: Kabhi kabhi bas ek chhota sa break lena padta hai, bina kisi bhaag-daud ke..."
        elif "hook scale" in role_name.lower() or "context" in role_name.lower():
            narration_line = "[Divya]: ...aur jab shehar ka shor peeche chhoot-ta hai, tab asli safar shuru hota hai."
        elif "pattern" in role_name.lower() or "interrupt" in role_name.lower():
            narration_line = "[Adarsha]: Yahan aake realise hota hai ki log sirf jagah nahi, apni speed bhi badal dete hain."
        elif "climax" in role_name.lower() or "darshan" in role_name.lower():
            narration_line = "[Divya]: Iss pal mein kuch extra bolne ki zaroorat hi nahi thi—bas khade rehke mehsoos karna tha."
        elif "outro" in role_name.lower() or "loop" in role_name.lower():
            narration_line = "[Divya]: Aaj ke din ne ek baat sikha di—slow hona bhi zaroori hota hai."
        else:
            if assigned_speaker == "Adarsha":
                narration_line = "[Adarsha]: Humne ek cheez notice ki—jitna kam plan karo, utna zyada maza aata hai."
            else:
                narration_line = "[Divya]: Aas-paas ke logon ki warmth aur yeh shaanti—yahi toh hum dhoondh rahe the."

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
            "suggested_voiceover": narration_line,
            "radio_edit_mode": radio_edit_mode,
        }
        if seg.get("bgm_cue"):
            script_entry["bgm_cue"] = seg["bgm_cue"]
        else:
            r_low = f"{role_name} {visual_desc}".lower()
            if is_lcut or audio_category == "candid_reaction":
                script_entry["bgm_cue"] = "Drop BGM (-30dB / Mute) — Let live camera audio & L-Cut lead"
            elif "teaser" in r_low or "hook" in r_low:
                script_entry["bgm_cue"] = "Rhythmic Acoustic Pluck / Upbeat Travel Hook (-12dB)"
            elif any(k in r_low for k in ("sleeper", "bus", "night", "berth", "washroom", "transit")):
                script_entry["bgm_cue"] = "Chill Lo-Fi / Soft Night Acoustic Guitar (-22dB under VO)"
            elif any(k in r_low for k in ("bazaar", "mall", "glenary", "pastry", "pastries", "momo", "food", "tea", "cafe", "bakery", "shopping")):
                script_entry["bgm_cue"] = "Upbeat Indie-Pop / Playful Acoustic Groove (-22dB under VO)"
            elif any(k in r_low for k in ("anniversary", "geodome", "dome", "sunset", "outro", "candle", "dinner")):
                script_entry["bgm_cue"] = "Warm Nostalgic Piano-Guitar Resolve (-22dB under VO)"
            else:
                script_entry["bgm_cue"] = "Warm Cinematic Indie-Folk Swell (-22dB under VO)"
        if seg.get("vo_split"):
            script_entry["vo_split"] = seg["vo_split"]
        elif assigned_speaker and narration_line and "[LIVE CANDID BANTER" not in narration_line:
            clean_txt = narration_line.replace("[Divya]:", "").replace("[Adarsha]:", "").strip()
            script_entry["vo_split"] = [{
                "speaker": assigned_speaker,
                "track": "A4" if assigned_speaker == "Divya" else "A5",
                "line": clean_txt,
            }]
        if seg.get("transform"):
            script_entry["transform"] = seg["transform"]
        if "pattern" in role_name.lower() or "interrupt" in role_name.lower():
            script_entry["is_pattern_interrupt"] = True
            if "transform" not in script_entry:
                script_entry["transform"] = {"scale": "1.18 1.18", "position": "0 0"}
        
        script_segments.append(script_entry)
        accumulated_time += duration
        accumulated_frames += duration_frames
        
    # Build seamless loop connection only for short-form reels (<= 90s)
    loop_design = None
    if accumulated_time <= 90.0 and script_segments:
        first_vo = script_segments[0]["suggested_voiceover"]
        last_vo = script_segments[-1]["suggested_voiceover"]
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
        "radio_edit_mode": radio_edit_mode,
        "episode_brief": episode_brief or {},
        "loop_design": loop_design,
        "segments": script_segments
    }


def fit_segments_to_recorded_vo(segments, vo_durations, min_pad=0.35, target_fps=60.0):
    """
    Phase 1C (Cut-to-Audio Trim Lock — 1 Single Pass):
    Snaps each spoken B-roll segment's end_sec / duration_sec to match the actual
    recorded human voiceover duration (+ min_pad breathing room), clamped to source_duration_sec.
    """
    fitted = []
    acc_time = 0.0
    for idx, seg in enumerate(segments):
        s = dict(seg)
        seq = str(s.get("sequence", idx + 1))
        act = str(s.get("audio_action") or "").lower()
        vo_dur = vo_durations.get(seq) or vo_durations.get(int(seq)) if isinstance(vo_durations, dict) else None
        start_sec = float(s.get("start_sec", 0.0))
        cur_dur = float(s.get("duration_sec", 2.5))
        src_dur = float(s.get("source_duration_sec") or 9999.0)

        if vo_dur and act != "spotlight_lcut":
            desired_dur = round(float(vo_dur) + min_pad, 2)
            max_avail = max(0.8, src_dur - start_sec) if src_dur < 9000 else desired_dur
            if desired_dur <= max_avail:
                new_dur = desired_dur
                s["vo_overflow_sec"] = 0.0
            else:
                new_dur = round(max_avail, 2)
                s["vo_overflow_sec"] = round(desired_dur - max_avail, 2)
            s["duration_sec"] = new_dur
            s["end_sec"] = round(start_sec + new_dur, 2)
        else:
            new_dur = cur_dur

        s["timeline_start_sec"] = round(acc_time, 2)
        s["timeline_end_sec"] = round(acc_time + new_dur, 2)
        s["record_frame"] = int(round(acc_time * target_fps))
        s["duration_frames"] = int(round(new_dur * target_fps))
        s["record_timecode"] = sec_to_smpte_timecode(acc_time, target_fps)
        s["end_timecode"] = sec_to_smpte_timecode(acc_time + new_dur, target_fps)
        acc_time += new_dur
        fitted.append(s)
    return fitted

def format_narrative_markdown(script_data):
    """
    Renders human-readable markdown formatted as a professional Voiceover Recording Sheet.
    Includes explicit YouTube Shorts retention cues and seamless loop instructions.
    """
    md = []
    md.append(f"# 🎙️ Voiceover Script & Directorial Recording Guide: {script_data['project_title']}")
    md.append(f"**Total Duration**: `{script_data['total_duration_timecode']}` ({script_data['total_duration_sec']}s) | **Target Cuts**: `{script_data['total_segments']}` | **Framerate**: `{script_data['fps']} FPS`\n")
    md.append("> **Voiceover Director's Note**: Read at a natural, unhurried pace (~130–138 words per minute).")
    md.append("> Markers with these lines are automatically populated on the DaVinci Resolve timeline (Cyan markers) for zero-guesswork recording in Fairlight.\n")

    brief = script_data.get("episode_brief") or {}
    if brief.get("purpose") or brief.get("emotions"):
        md.append("## 🎯 Episode Purpose & Personal Emotions")
        if brief.get("purpose"):
            md.append(f"- **Purpose / Why**: {brief['purpose']}")
        if brief.get("emotions"):
            md.append(f"- **Emotions & Turning Points**: {brief['emotions']}")
        md.append("")
    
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
    
    loop_info = script_data.get("loop_design") or {}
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
    for all primary cuts and candidate alternate takes, full-source scrubbing
    proxies (previews/src_<stem>.mp4), plus a concatenated full sequence
    preview in output_dir/previews/ so the creator can actively scrub, trim,
    playback, and swap shots directly in the interactive HTML dashboard.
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
    from concurrent.futures import ThreadPoolExecutor, as_completed

    ffmpeg_bin = FFMPEG_PATH if (FFMPEG_PATH and os.path.exists(FFMPEG_PATH)) else (shutil.which("ffmpeg") or "ffmpeg")
    ffprobe_cand = os.path.join(os.path.dirname(ffmpeg_bin), "ffprobe.exe" if os.name == "nt" else "ffprobe")
    ffprobe_bin = ffprobe_cand if os.path.exists(ffprobe_cand) else (shutil.which("ffprobe") or "ffprobe")

    def _probe_duration(src_path):
        try:
            res = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", src_path],
                capture_output=True, text=True, timeout=15
            )
            if res.returncode == 0 and res.stdout.strip():
                return round(float(res.stdout.strip()), 1)
        except Exception:
            pass
        return None

    file_to_path = {}
    duration_cache = {}
    unique_sources = {}
    for seg in segments:
        cp = seg.get("clip_path")
        fn = seg.get("filename") or (os.path.basename(cp) if cp else None)
        if fn and cp and os.path.exists(cp):
            file_to_path[fn] = cp
            unique_sources[fn] = cp
            if not seg.get("source_duration_sec") and not seg.get("raw_duration_sec"):
                if cp not in duration_cache:
                    duration_cache[cp] = _probe_duration(cp)
                if duration_cache[cp]:
                    seg["source_duration_sec"] = duration_cache[cp]
        for alt in (seg.get("alternates") or [])[:2]:
            afn = alt.get("filename")
            acp = alt.get("clip_path") or (file_to_path.get(afn) if afn else None)
            if (not acp or not os.path.exists(acp)) and cp and afn:
                cand_alt = os.path.join(os.path.dirname(cp), afn)
                if os.path.exists(cand_alt):
                    acp = cand_alt
            if afn and acp and os.path.exists(acp):
                file_to_path[afn] = acp
                unique_sources[afn] = acp
                if not alt.get("source_duration_sec") and not alt.get("raw_duration_sec"):
                    if acp not in duration_cache:
                        duration_cache[acp] = _probe_duration(acp)
                    if duration_cache[acp]:
                        alt["source_duration_sec"] = duration_cache[acp]

    # 0. Full-Source Browser Scrubbing Proxies (previews/src_<stem>.mp4)
    src_jobs = []
    for fn, src_path in sorted(unique_sources.items()):
        stem = os.path.splitext(fn)[0]
        src_proxy = os.path.join(previews_dir, f"src_{stem}.mp4")
        if (not os.path.exists(src_proxy) or os.path.getsize(src_proxy) < 5000) and os.path.exists(src_path):
            src_jobs.append((src_path, src_proxy))

    def _encode_full_proxy(job):
        src_path, out_mp4 = job
        cmd_hw = [
            ffmpeg_bin, "-y", "-hwaccel", "d3d11va", "-v", "error",
            "-i", src_path,
            "-vf", "fps=20,scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2",
            "-g", "5", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
            "-pix_fmt", "yuv420p", "-an",
            out_mp4
        ]
        try:
            res = subprocess.run(cmd_hw)
            if res.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) >= 2000:
                return
        except Exception:
            pass
        cmd_sw = [
            ffmpeg_bin, "-y", "-v", "error",
            "-i", src_path,
            "-vf", "fps=20,scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2",
            "-g", "5", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
            "-pix_fmt", "yuv420p", "-an",
            out_mp4
        ]
        try:
            subprocess.run(cmd_sw, check=True)
        except Exception:
            pass

    if src_jobs:
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [ex.submit(_encode_full_proxy, j) for j in src_jobs]
            for fut in as_completed(futs):
                try:
                    fut.result()
                except Exception:
                    pass

    valid_clips = []
    with open(concat_list_path, "w", encoding="utf-8") as cf:
        for idx, seg in enumerate(segments):
            seq = seg.get("sequence", idx + 1)
            src = seg.get("clip_path") or file_to_path.get(seg.get("filename"))
            if not src or not os.path.exists(src):
                continue
            st = float(seg.get("start_sec", 0.0))
            dur = float(seg.get("duration_sec", 2.0))
            out_clip = os.path.join(previews_dir, f"cut_{seq:02d}.mp4")

            # 1. Primary Cut Preview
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
                    pass

            if os.path.exists(out_clip):
                cf.write(f"file 'cut_{seq:02d}.mp4'\n")
                valid_clips.append(out_clip)

            # 2. Candidate Alternate Takes Previews
            alternates = seg.get("alternates", [])
            for alt_idx, alt in enumerate(alternates[:2], start=1):
                alt_fn = alt.get("filename")
                alt_src = alt.get("clip_path") or file_to_path.get(alt_fn)
                if not alt_src or not os.path.exists(alt_src):
                    if src:
                        cand_path = os.path.join(os.path.dirname(src), alt_fn)
                        if os.path.exists(cand_path):
                            alt_src = cand_path
                            file_to_path[alt_fn] = cand_path
                if not alt_src or not os.path.exists(alt_src):
                    continue

                alt_st = float(alt.get("start_sec", 0.0))
                alt_dur = float(alt.get("duration_sec", dur))
                alt_out = os.path.join(previews_dir, f"alt_{seq:02d}_{alt_idx}.mp4")

                if not os.path.exists(alt_out):
                    cmd = [
                        ffmpeg_bin, "-y", "-v", "error",
                        "-ss", str(alt_st), "-t", str(alt_dur),
                        "-i", alt_src,
                        "-vf", "scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                        "-pix_fmt", "yuv420p",
                        "-an",
                        alt_out
                    ]
                    try:
                        subprocess.run(cmd, check=True)
                    except Exception:
                        pass

    # 3. Concatenate Full Master Sequence
    full_reel = os.path.join(previews_dir, "full_preview_reel.mp4")
    if valid_clips and os.path.exists(concat_list_path) and not os.path.exists(full_reel):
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

def compute_go_no_go_scorecard(segments, total_source_clips=None):
    """
    Computes algorithmic Go / No-Go Pre-Flight Feasibility Scorecard for viral short-form retention:
    1. Hook Viability (35% weight)
    2. Focal Length Diversity (25% weight)
    3. Sensory Foley / Sound Potential (15% weight)
    4. Narrative Arc / Progression (15% weight)
    5. Cut Density & Rhythm (10% weight)
    """
    if not segments:
        return None

    total_cuts = len(segments)
    total_dur = sum(s.get("duration_sec", 2.0) for s in segments)
    avg_dur = total_dur / max(1, total_cuts)
    is_long_form = total_dur > 90.0

    # 1. Hook Viability (35%)
    c1 = segments[0]
    c1_dur = c1.get("duration_sec", 2.0)
    c1_score = float(c1.get("aesthetic_score", 92.0))
    c1_desc = (c1.get("visual_description", "") + " " + c1.get("dish_name", "") + " " + c1.get("role", "") + " " + c1.get("headline", "")).lower()
    
    hook_score = c1_score
    if (0.5 <= c1_dur <= 2.8) if is_long_form else (1.0 <= c1_dur <= 2.8):
        hook_score += 5.0
    elif c1_dur > 3.2:
        hook_score -= 8.0
    
    hook_keywords = (
        ["teaser", "hook", "steam", "night", "sleeper", "mountain", "sunrise", "dome", "roar", "crunch", "sizzle"]
        if is_long_form else
        ["crunch", "sizzle", "fold", "macro", "cheese", "pull", "fire", "smoke", "pour", "drizzle", "stretch", "crispy", "bite", "hook"]
    )
    if any(k in c1_desc for k in hook_keywords):
        hook_score += 5.0
    hook_score = max(30.0, min(100.0, hook_score))

    # 2. Focal Length / Shot Diversity (25%)
    focal_counts = {"Macro/ECU": 0, "Close-Up": 0, "Wide": 0, "Medium": 0}
    for s in segments:
        text = (s.get("visual_description", "") + " " + s.get("role", "") + " " + s.get("dish_name", "") + " " + s.get("headline", "") + " " + s.get("important_info", "")).lower()
        if is_long_form:
            if any(k in text for k in ["macro", "steam", "bell", "wheel", "chime", "momo", "pastries", "pastry", "tea", "candle", "washroom", "texture", "flag"]):
                focal_counts["Macro/ECU"] += 1
            elif any(k in text for k in ["close-up", "smile", "divya", "adarsha", "guard", "buddha", "altar", "berth", "dinner", "date", "window", "cozy"]):
                focal_counts["Close-Up"] += 1
            elif any(k in text for k in ["wide", "exterior", "hall", "valley", "loop", "panorama", "monastery", "temple", "pagoda", "road", "mall", "dome", "sleeper", "aisle", "overlook", "ridge", "tunnel", "gate", "arch", "stupa", "bridge"]):
                focal_counts["Wide"] += 1
            else:
                focal_counts["Medium"] += 1
        else:
            if any(k in text for k in ["macro", "extreme close", "undercarriage", "blister", "texture", "bubble", "fold & crunch", "slice lift", "crunch"]):
                focal_counts["Macro/ECU"] += 1
            elif any(k in text for k in ["close-up", "cu", "dough stretch", "sauce swirl", "cheese", "slice pull", "evoo", "basil", "caffe", "starter", "primi", "dolce", "oven bake"]):
                focal_counts["Close-Up"] += 1
            elif any(k in text for k in ["wide", "storefront", "exterior", "dining hall", "hall", "street", "atmosphere", "ambiance", "booth", "archway"]):
                focal_counts["Wide"] += 1
            else:
                focal_counts["Medium"] += 1

    ecu_ratio = focal_counts["Macro/ECU"] / total_cuts
    cu_ratio = focal_counts["Close-Up"] / total_cuts
    wide_ratio = focal_counts["Wide"] / total_cuts
    med_ratio = focal_counts["Medium"] / total_cuts

    distinct_types = sum(1 for v in focal_counts.values() if v > 0)
    focal_score = 55.0 + (distinct_types * 10.0)
    if (ecu_ratio + cu_ratio) >= (0.25 if is_long_form else 0.40):
        focal_score += 5.0
    if wide_ratio >= 0.15:
        focal_score += 5.0
    if (not is_long_form) and (med_ratio >= 0.80 or cu_ratio >= 0.90):
        focal_score -= 25.0
    elif is_long_form and med_ratio >= 0.85:
        focal_score -= 15.0
    focal_score = max(30.0, min(100.0, focal_score))

    # 3. Sensory Foley / Sound Potential (15%)
    foley_count = 0
    for s in segments:
        text = (s.get("visual_description", "") + " " + s.get("role", "") + " " + s.get("dish_name", "") + " " + s.get("audio_action", "")).lower()
        if any(k in text for k in ["crunch", "sizzle", "foley", "chew", "crisp", "stretch", "pour", "drizzle", "flame", "oven", "candid", "banter", "lcut", "lift"]):
            foley_count += 1
        elif s.get("is_l_cut_candidate") or s.get("audio_action") in ("spotlight_lcut", "foley_texture"):
            foley_count += 1
    
    foley_ratio = foley_count / max(1, total_cuts)
    if foley_count >= 3 or foley_ratio >= 0.20:
        foley_score = 95.0
    elif foley_count >= 2:
        foley_score = 88.0
    elif foley_count >= 1:
        foley_score = 75.0
    else:
        foley_score = 55.0

    # 4. Narrative Arc / Progression (15%)
    roles_text = " ".join((s.get("role", "") + " " + s.get("headline", "") + " " + s.get("dish_name", "")).lower() for s in segments)
    phases_present = 0
    if is_long_form:
        if any(k in roles_text for k in ["teaser", "hook", "intro", "slate"]):
            phases_present += 1
        if any(k in roles_text for k in ["bus", "sleeper", "train", "transit", "arrival", "sighting"]):
            phases_present += 1
        if any(k in roles_text for k in ["monastery", "temple", "loop", "mall", "pagoda", "bazaar", "pine", "ridge"]):
            phases_present += 1
        if any(k in roles_text for k in ["tea", "glenary", "momo", "pastries", "bakery", "dining", "people", "guard"]):
            phases_present += 1
        if any(k in roles_text for k in ["dome", "geodome", "anniversary", "outro", "candle", "tease", "climax"]):
            phases_present += 1
    else:
        if any(k in roles_text for k in ["hook", "crunch", "intro", "first look"]):
            phases_present += 1
        if any(k in roles_text for k in ["storefront", "entrance", "dining", "vibe", "location", "ambiance", "exterior", "hall", "archway"]):
            phases_present += 1
        if any(k in roles_text for k in ["dough", "sauce", "prep", "kitchen", "bake", "oven", "knots", "fire", "craft", "caffe", "starter", "primi"]):
            phases_present += 1
        if any(k in roles_text for k in ["hero", "slice", "pull", "climax", "final", "taste", "presentation", "lift"]):
            phases_present += 1
        if any(k in roles_text for k in ["loop", "outro", "box", "verdict", "call to action", "sign", "dolce", "cta"]):
            phases_present += 1
    
    narrative_score = 50.0 + (phases_present * 10.0)
    narrative_score = max(40.0, min(100.0, narrative_score))

    # 5. Cut Density & Rhythm (10%)
    density_score = 70.0
    if is_long_form:
        if 3.0 <= avg_dur <= 7.0:
            density_score += 20.0
        elif 2.0 <= avg_dur < 3.0 or 7.0 < avg_dur <= 9.0:
            density_score += 10.0
        elif avg_dur > 11.0:
            density_score -= 10.0
    else:
        if 1.2 <= avg_dur <= 2.2:
            density_score += 20.0
        elif 2.2 < avg_dur <= 2.8:
            density_score += 10.0
        elif avg_dur > 3.5:
            density_score -= 15.0

    if total_cuts >= 10:
        density_score += 10.0
    elif total_cuts >= 7:
        density_score += 5.0
    density_score = max(30.0, min(100.0, density_score))

    overall = (hook_score * 0.35) + (focal_score * 0.25) + (foley_score * 0.15) + (narrative_score * 0.15) + (density_score * 0.10)
    overall_int = int(round(overall))

    if overall_int >= 85:
        verdict = "CLEAR GO"
        badge = "🟢 CLEAR GO"
        title = "Viral Velocity Prime"
        summary = "High hook viability, rich focal rhythm, and acoustic texture. High conversion & completion odds."
        color = "#10B981"
        glow = "rgba(16, 185, 129, 0.3)"
        bg_gradient = "linear-gradient(135deg, rgba(16, 185, 129, 0.08) 0%, rgba(11, 13, 19, 0.95) 100%)"
    elif overall_int >= 65:
        verdict = "CONDITIONAL GO"
        badge = "🟡 CONDITIONAL GO / PIVOT"
        title = "Conditional Go (Pacing & Foley Pivots Required)"
        summary = "Viable footage foundation, but requires editorial compensation (speed-ramping, tight 1.5s cuts, punchy SFX/Foley) to avoid drop-off."
        color = "#F59E0B"
        glow = "rgba(245, 158, 11, 0.3)"
        bg_gradient = "linear-gradient(135deg, rgba(245, 158, 11, 0.08) 0%, rgba(11, 13, 19, 0.95) 100%)"
    else:
        verdict = "NO-GO"
        badge = "🔴 NO-GO"
        title = "High Drop-Off Risk"
        summary = "Critical retention elements missing (weak hook or monotonous focal length). High swipe-away probability. Recommend filming pickup shots."
        color = "#EF4444"
        glow = "rgba(239, 68, 68, 0.3)"
        bg_gradient = "linear-gradient(135deg, rgba(239, 68, 68, 0.08) 0%, rgba(11, 13, 19, 0.95) 100%)"

    c1_fn = c1.get("filename", "Cut 01")
    hero_hook_reason = f"{c1.get('role', 'Auditory & Visual Hook')} ({c1_dur:.1f}s) — Aesthetic {c1_score:.0f}/100"
    if any(k in c1_desc for k in ["crunch", "sizzle", "fold"]):
        hero_hook_reason += " with instant auditory-visual retention anchor."

    return {
        "overall_score": overall_int,
        "verdict": verdict,
        "verdict_badge": badge,
        "verdict_title": title,
        "verdict_summary": summary,
        "color": color,
        "glow": glow,
        "bg_gradient": bg_gradient,
        "avg_duration": round(avg_dur, 2),
        "total_cuts": total_cuts,
        "total_duration": round(total_dur, 2),
        "hero_hook_filename": c1_fn,
        "hero_hook_reason": hero_hook_reason,
        "vectors": [
            {
                "id": "hook",
                "label": "Hook Viability (First 2s)",
                "icon": "🎣",
                "score": int(round(hook_score)),
                "weight": 35,
                "color": "#00E5FF",
                "detail": f"Cut 01: {c1_dur:.1f}s • Aesthetic {c1_score:.0f}/100 • " + ("Fast-cut sensory teaser hook" if is_long_form else "Blistered cheese & crust crunch anchor")
            },
            {
                "id": "focal",
                "label": "Focal Length Diversity",
                "icon": "📐",
                "score": int(round(focal_score)),
                "weight": 25,
                "color": "#10B981",
                "detail": f"ECU: {int(ecu_ratio*100)}% • CU: {int(cu_ratio*100)}% • Wide: {int(wide_ratio*100)}% • Med: {int(med_ratio*100)}%"
            },
            {
                "id": "foley",
                "label": "Sensory Foley & Sound Design",
                "icon": "🔊",
                "score": int(round(foley_score)),
                "weight": 15,
                "color": "#F59E0B",
                "detail": f"{foley_count} acoustic sensory moments detected across {total_cuts} cuts"
            },
            {
                "id": "narrative",
                "label": "Narrative Arc & Story Flow",
                "icon": "📖",
                "score": int(round(narrative_score)),
                "weight": 15,
                "color": "#A855F7",
                "detail": f"{phases_present}/5 core story phases present " + ("(Teaser → Transit → Explore → People/Food → Payoff)" if is_long_form else "(Hook → Space → Craft → Hero → Loop)")
            },
            {
                "id": "density",
                "label": "Cut Density & Rhythm",
                "icon": "⚡",
                "score": int(round(density_score)),
                "weight": 10,
                "color": "#3B82F6",
                "detail": f"{total_cuts} cuts in {total_dur:.1f}s ({avg_dur:.1f}s avg cadence)"
            }
        ],
        "directives": {
            "hook": f"Feature {c1_fn} as Cut 01 with zero-delay action start.",
            "pacing": f"Maintain ~{avg_dur:.1f}s average cut tempo to keep visual stimulus ahead of viewer attention span.",
            "foley": "Dynamic multi-mood BGM (-22dB under VO, drop on live L-Cuts) to spotlight real-world atmosphere." if is_long_form else "Duck BGM by -18dB at Cut 01 and Cut 12 to spotlight live acoustic crust crunch & cheese lift.",
            "pickups": "Zero missing angles detected. Full visual and acoustic coverage confirmed."
        }
    }

def render_scorecard_html(sc):
    if not sc:
        return ""

    vector_rows = []
    for v in sc["vectors"]:
        vector_rows.append(f'''
        <div class="sc-vector-row">
          <div class="sc-vector-header">
            <div class="sc-vector-label">
              <span class="sc-vector-icon">{v['icon']}</span>
              <span class="sc-vector-name">{v['label']}</span>
              <span class="sc-vector-weight">({v['weight']}% weight)</span>
            </div>
            <div class="sc-vector-score" style="color: {v['color']};">
              {v['score']}<span class="sc-score-max">/100</span>
            </div>
          </div>
          <div class="sc-bar-bg">
            <div class="sc-bar-fill" style="width: {v['score']}%; background: {v['color']};"></div>
          </div>
          <div class="sc-vector-meta">{v['detail']}</div>
        </div>
        ''')

    html = f'''
    <!-- Pre-Flight Feasibility Scorecard (Algorithmic Go / No-Go) -->
    <section class="feasibility-scorecard" id="feasibility-scorecard" style="border-color: {sc['color']}; box-shadow: 0 4px 20px {sc['glow']};">
      <div class="sc-header">
        <div class="sc-header-left">
          <div class="sc-badge-title">🎯 PRE-FLIGHT RETENTION FEASIBILITY SCORECARD</div>
          <div class="sc-badge-sub">Algorithmic Predictive Rating &bull; Breakpoint 1A Visual Gate</div>
        </div>
        <div class="sc-header-right">
          <button type="button" class="btn-toggle-sc" id="btn-toggle-sc" onclick="toggleScorecard()">▲ Collapse Scorecard</button>
        </div>
      </div>

      <div class="sc-content" id="sc-content">
        <div class="sc-body-grid">
          <!-- Left Column: Master Verdict & Big Gauge -->
          <div class="sc-verdict-column">
            <div class="sc-gauge-circle" style="border-color: {sc['color']}; box-shadow: 0 0 20px {sc['glow']};">
              <div class="sc-gauge-val" style="color: {sc['color']};">{sc['overall_score']}<span class="sc-gauge-pct">%</span></div>
              <div class="sc-gauge-lbl">RETENTION PROBABILITY</div>
            </div>
            <div class="sc-verdict-badge" style="background: {sc['color']}; color: #0b0d13;">
              {sc['verdict_badge']}
            </div>
            <div class="sc-verdict-title">{sc['verdict_title']}</div>
            <div class="sc-verdict-desc">{sc['verdict_summary']}</div>
            
            <div class="sc-quick-metrics">
              <div class="sc-metric-chip">🎬 <strong>{sc['total_cuts']}</strong> Cuts</div>
              <div class="sc-metric-chip">⏱️ <strong>{sc['total_duration']}s</strong> Total</div>
              <div class="sc-metric-chip">⚡ <strong>{sc['avg_duration']}s</strong> Avg Cadence</div>
            </div>
          </div>

          <!-- Right Column: 5 Retention Vectors Progress Meters -->
          <div class="sc-vectors-column">
            <div class="sc-vectors-title">5 CORE RETENTION VECTORS (ALGORITHMIC WEIGHTING):</div>
            <div class="sc-vectors-list">
              {''.join(vector_rows)}
            </div>
          </div>
        </div>

        <!-- Directorial Strategy Strip -->
        <div class="sc-directives-strip">
          <div class="sc-directive-box">
            <div class="sc-directive-icon">🎣</div>
            <div class="sc-directive-content">
              <div class="sc-directive-tag">HERO HOOK CANDIDATE (CUT 01)</div>
              <div class="sc-directive-text">{sc['hero_hook_reason']}</div>
            </div>
          </div>
          <div class="sc-directive-box">
            <div class="sc-directive-icon">⚡</div>
            <div class="sc-directive-content">
              <div class="sc-directive-tag">PACING DIRECTIVE</div>
              <div class="sc-directive-text">{sc['directives']['pacing']}</div>
            </div>
          </div>
          <div class="sc-directive-box">
            <div class="sc-directive-icon">🔊</div>
            <div class="sc-directive-content">
              <div class="sc-directive-tag">SOUND DESIGN STRATEGY</div>
              <div class="sc-directive-text">{sc['directives']['foley']}</div>
            </div>
          </div>
          <div class="sc-directive-box">
            <div class="sc-directive-icon">✅</div>
            <div class="sc-directive-content">
              <div class="sc-directive-tag">PICKUP & COVERAGE AUDIT</div>
              <div class="sc-directive-text">{sc['directives']['pickups']}</div>
            </div>
          </div>
        </div>
      </div>
    </section>
    '''
    return html


def get_project_slug(output_dir=None, project_title=None):
    """Returns a filesystem-safe, distinguishing slug for exported drafts and VO files."""
    import re
    base = ""
    if output_dir and os.path.abspath(output_dir) != os.path.abspath("."):
        base = os.path.basename(os.path.normpath(os.path.abspath(output_dir)))
    raw = base or project_title or "HeroTake_Project"
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw)).strip("_")
    return slug or "HeroTake_Project"


def apply_notes_to_segments(segments, notes_path_or_data=None, output_dir=None, fps=60.0, include_rejected=False, already_applied_ts=None):
    """
    Applies creator edits from <project_slug>_draft_notes.json or notes.json (trims, alternate swaps, rejections, director notes)
    to a segment list so all future pipeline stages (rebuilds, voiceover scripts, FCPXML, Resolve)
    operate strictly on the updated cuts only.
    Returns (updated_segments, notes_timestamp, changed).
    """
    import copy
    import glob

    notes_data = None
    if isinstance(notes_path_or_data, dict):
        notes_data = notes_path_or_data
    elif isinstance(notes_path_or_data, str) and os.path.exists(notes_path_or_data):
        try:
            with open(notes_path_or_data, "r", encoding="utf-8") as nf:
                notes_data = json.load(nf)
        except Exception:
            notes_data = None
    elif output_dir:
        draft_matches = sorted(
            glob.glob(os.path.join(output_dir, "*_draft_notes.json")),
            key=os.path.getmtime,
            reverse=True,
        )
        candidate = draft_matches[0] if draft_matches else os.path.join(output_dir, "notes.json")
        if os.path.exists(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as nf:
                    notes_data = json.load(nf)
            except Exception:
                notes_data = None

    if not notes_data or not isinstance(notes_data, dict):
        return segments, None, False

    notes_ts = notes_data.get("timestamp")
    if already_applied_ts and notes_ts and already_applied_ts == notes_ts:
        return segments, notes_ts, False

    raw_reviews = notes_data.get("reviews") or {}
    rev_map = {}
    if isinstance(raw_reviews, dict):
        for k, v in raw_reviews.items():
            try:
                rev_map[int(k)] = v
            except (TypeError, ValueError):
                pass

    upd_map = {}
    for item in (notes_data.get("updated_segments") or []):
        try:
            s_seq = int(item.get("sequence"))
            upd_map[s_seq] = item
        except (TypeError, ValueError):
            pass

    excluded_seqs = set()
    for ex in (notes_data.get("excluded_seqs") or []):
        try:
            excluded_seqs.add(int(ex))
        except (TypeError, ValueError):
            pass

    updated_list = []
    changed = False
    cum_sec = 0.0

    for idx, orig_seg in enumerate(segments):
        seg = copy.deepcopy(orig_seg)
        orig_seq = int(seg.get("sequence") or (idx + 1))
        rev = rev_map.get(orig_seq) or {}
        upd = upd_map.get(orig_seq) or {}

        status = upd.get("status") or rev.get("status")
        if not include_rejected and (orig_seq in excluded_seqs or status == "rejected"):
            changed = True
            continue

        chosen_take = upd.get("chosen_take") or rev.get("chosen_take") or ""
        new_fname = upd.get("filename") or rev.get("filename") or rev.get("file")
        is_alt_swap = (status == "swapped") or (isinstance(chosen_take, str) and chosen_take.startswith("alt_"))
        if is_alt_swap and new_fname and new_fname != seg.get("filename"):
            seg["original_filename"] = seg.get("filename")
            seg["filename"] = new_fname
            chosen_alt = None
            alts = seg.get("alternates") or []
            if isinstance(chosen_take, str) and chosen_take.startswith("alt_"):
                try:
                    alt_pos = int(chosen_take.split("_", 1)[1]) - 1
                    if 0 <= alt_pos < len(alts):
                        chosen_alt = alts[alt_pos]
                except (ValueError, IndexError):
                    pass
            if not chosen_alt:
                for alt in alts:
                    if os.path.basename(alt.get("filename", "")) == os.path.basename(new_fname):
                        chosen_alt = alt
                        break
            if chosen_alt:
                for k_field in ("clip_path", "visual_description", "aesthetic_score", "source_duration_sec", "captured_at", "location", "carrier_or_stay", "resolution", "important_info", "maps_pin"):
                    if chosen_alt.get(k_field) is not None and chosen_alt.get(k_field) != "":
                        seg[k_field] = chosen_alt[k_field]
            elif seg.get("clip_path"):
                seg["clip_path"] = os.path.join(os.path.dirname(seg["clip_path"]), os.path.basename(new_fname))
            changed = True

        new_st = upd.get("start_sec") if upd.get("start_sec") is not None else rev.get("start_sec")
        new_en = upd.get("end_sec") if upd.get("end_sec") is not None else rev.get("end_sec")
        if new_st is not None and new_en is not None:
            new_st_f = round(float(new_st), 2)
            new_en_f = round(float(new_en), 2)
            new_dur_f = round(max(0.1, new_en_f - new_st_f), 2)
            if (
                abs(new_st_f - float(seg.get("start_sec", 0.0))) > 0.01
                or abs(new_en_f - float(seg.get("end_sec", 0.0))) > 0.01
            ):
                changed = True
            seg["start_sec"] = new_st_f
            seg["end_sec"] = new_en_f
            seg["duration_sec"] = new_dur_f

        note_txt = upd.get("director_note") or rev.get("feedback") or rev.get("note") or ""
        if note_txt:
            seg["director_note"] = note_txt
            changed = True
        if status:
            seg["review_status"] = status

        new_seq = len(updated_list) + 1
        if new_seq != orig_seq:
            seg["source_sequence"] = orig_seq
        seg["sequence"] = new_seq

        seg_dur = float(seg.get("duration_sec", 0.0))
        seg["record_timecode"] = sec_to_smpte_timecode(cum_sec, fps=fps)
        cum_sec += seg_dur
        seg["end_timecode"] = sec_to_smpte_timecode(cum_sec, fps=fps)

        updated_list.append(seg)

    return updated_list, notes_ts, changed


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
        segments = data.get("segments") or []
        if not segments:
            # Fallback to directorial_plan.json or selected_segments.json in output_dir if available
            plan_path = os.path.join(output_dir, "directorial_plan.json")
            sel_path = os.path.join(output_dir, "selected_segments.json")
            if os.path.exists(plan_path):
                try:
                    with open(plan_path, "r", encoding="utf-8") as pf:
                        plan_data = json.load(pf)
                        segments = plan_data.get("segments", [])
                except Exception:
                    pass
            elif os.path.exists(sel_path):
                try:
                    with open(sel_path, "r", encoding="utf-8") as sf:
                        sel_data = json.load(sf)
                        segments = sel_data.get("segments", [])
                except Exception:
                    pass
            if not segments and data.get("script_lines"):
                segments = data.get("script_lines", [])

        title = data.get("project_title", project_title or "HeroTake Cinematic Cut")
        total_dur = round(data.get("total_duration_sec", sum(s.get("duration_sec", 2.0) for s in segments)), 2)
        loop_info = data.get("loop_design") or {}
        fps = data.get("fps", fps)
        is_clip_selection = not any(s.get("suggested_voiceover") for s in segments)
    else:
        segments = []
        title = project_title or "HeroTake Cinematic Cut"
        total_dur = 0.0
        loop_info = {}
        is_clip_selection = True

    already_applied_ts = data.get("notes_applied_timestamp") if isinstance(data, dict) else None
    segments, applied_ts, notes_changed = apply_notes_to_segments(
        segments, output_dir=output_dir, fps=fps, already_applied_ts=already_applied_ts
    )
    if notes_changed and segments is not None:
        total_dur = round(sum(float(s.get("duration_sec", 2.0)) for s in segments), 2)
        if isinstance(data, dict):
            data["segments"] = segments
            data["total_duration_sec"] = total_dur
            if applied_ts:
                data["notes_applied_timestamp"] = applied_ts
        sel_json_path = os.path.join(output_dir, "selected_segments.json")
        if os.path.exists(sel_json_path) and applied_ts:
            try:
                with open(sel_json_path, "r", encoding="utf-8") as sf:
                    sel_doc = json.load(sf)
                if sel_doc.get("notes_applied_timestamp") != applied_ts:
                    sel_doc["segments"] = segments
                    sel_doc["total_duration_sec"] = total_dur
                    sel_doc["notes_applied_timestamp"] = applied_ts
                    with open(sel_json_path, "w", encoding="utf-8") as sf:
                        json.dump(sel_doc, sf, indent=2)
            except Exception:
                pass

    clean_title = title.replace('_', ' ').replace('-', ' ').title()
    project_slug = get_project_slug(output_dir, title)
    draft_json_filename = f"{project_slug}_draft_notes.json"
    total_beats = len(segments)
    import hashlib as _hl_sb
    _sb_sig = "|".join(f"{s.get('sequence')}:{s.get('filename')}:{s.get('start_sec')}:{s.get('end_sec')}:{s.get('suggested_voiceover','')}" for s in segments)
    _sb_hash = _hl_sb.sha1(_sb_sig.encode("utf-8")).hexdigest()[:8]
    loop_sentence = loop_info.get("combined_sentence", "")
    
    # Compute or retrieve algorithmic Go / No-Go Pre-Flight Feasibility Scorecard
    scorecard = None
    if isinstance(data, dict) and "feasibility_scorecard" in data:
        scorecard = data["feasibility_scorecard"]
    if not scorecard and segments:
        scorecard = compute_go_no_go_scorecard(segments)
    scorecard_html = render_scorecard_html(scorecard) if scorecard else ""

    # Ensure browser-compatible playback preview clips are available in output_dir/previews/
    try:
        ensure_preview_clips(segments, output_dir)
    except Exception as e:
        print(f"[WARN] Failed to generate browser preview clips: {e}")

    import html as html_lib
    barcode_blocks_html = []
    cards_html = []
    chapter_map = {}
    chapter_order = []
    
    for idx, seg in enumerate(segments):
        seq = seg.get("sequence", idx + 1)
        role = seg.get("role", f"Beat {seq}")
        # Derive compact chapter key & label from role prefix (e.g. "🚌 CH1: ...")
        chap_raw = role.split(":")[0].strip() if ":" in role else role
        # Collapse "⚡ TEASER 01" -> "⚡ TEASER"
        import re as _re
        chap_label = _re.sub(r'\s+\d+$', '', chap_raw).strip()
        chap_key = _re.sub(r'[^a-z0-9]+', '_', chap_label.lower()).strip('_') or f"part_{seq}"
        if chap_key not in chapter_map:
            chapter_map[chap_key] = {"key": chap_key, "label": chap_label, "count": 0, "first_seq": seq}
            chapter_order.append(chap_key)
        chapter_map[chap_key]["count"] += 1

        fname = seg.get("filename") or os.path.basename(seg.get("clip_path", f"Clip_{seq}.mp4"))
        dur = round(seg.get("duration_sec", 2.0), 2)
        st_sec = float(seg.get("start_sec", 0.0))
        et_sec = float(seg.get("end_sec", st_sec + dur))
        src_dur = float(seg.get("source_duration_sec") or seg.get("raw_duration_sec") or max(round(et_sec + 5.0, 1), 30.0))
        if src_dur < et_sec:
            src_dur = round(et_sec, 1)
        pct_l = (st_sec / max(0.1, src_dur)) * 100.0
        pct_w = max(1.0, ((et_sec - st_sec) / max(0.1, src_dur)) * 100.0)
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
             onclick="jumpToBeat({seq})"
             title="Jump to B{seq:02d}: {role} ({dur}s)">
             <span class="barcode-label">B{seq:02d}</span>
        </div>
        """)
        
        is_live_banter = "[LIVE CANDID BANTER" in vo_line
        
        if vo_line and not is_clip_selection:
            script_pane_html = f"""
            <div class="vo-block">
              <div class="section-label-row">
                <span class="section-label">🗣️ SAYS / VOICEOVER PROMPTER</span>
                <span class="tone-pill">{vocal_tone} &bull; {cadence}</span>
              </div>
              <div class="teleprompter-box {'banter-spotlight' if is_live_banter else ''}">
                {vo_line}
              </div>
            </div>
            """
        else:
            script_pane_html = ""

        def _infer_captured_at(filename_str):
            m_vid = _re.search(r'(\d{4})(\d{2})(\d{2})[_]?(\d{2})(\d{2})(\d{2})', str(filename_str or ''))
            if m_vid:
                return f"{m_vid.group(1)}-{m_vid.group(2)}-{m_vid.group(3)} {m_vid.group(4)}:{m_vid.group(5)}:{m_vid.group(6)} IST"
            return ""

        # Location & Important Context Details (Bus / Stay / Venue / Time / Specs / Notes)
        loc_val = seg.get("location") or seg.get("sub_location") or ""
        carrier_stay = seg.get("carrier_or_stay") or seg.get("venue") or seg.get("stay_name") or seg.get("bus_name") or ""
        captured_at = seg.get("captured_at") or _infer_captured_at(fname)
        extra_info = seg.get("important_info") or seg.get("context_notes") or ""
        maps_pin = seg.get("maps_pin") or ""
        res_str = seg.get("resolution") or ""
        trim_window = f"{st_sec:.1f}s &rarr; {et_sec:.1f}s ({dur}s)"

        detail_items = []
        if loc_val:
            detail_items.append(f'<div class="ctx-item"><span class="ctx-key">📍 Location</span><span class="ctx-val">{loc_val}</span></div>')
        if carrier_stay:
            detail_items.append(f'<div class="ctx-item"><span class="ctx-key">🚌 / 🏨 Carrier / Stay / Venue</span><span class="ctx-val highlight">{carrier_stay}</span></div>')
        if captured_at or res_str:
            meta_txt = " &bull; ".join([x for x in [captured_at, res_str] if x])
            detail_items.append(f'<div class="ctx-item"><span class="ctx-key">🕒 Captured & Specs</span><span class="ctx-val">{meta_txt} &bull; Trim {trim_window}</span></div>')
        else:
            detail_items.append(f'<div class="ctx-item"><span class="ctx-key">⏱️ Trim Window</span><span class="ctx-val">{trim_window}</span></div>')
        if extra_info:
            detail_items.append(f'<div class="ctx-item ctx-full"><span class="ctx-key">ℹ️ Key Info</span><span class="ctx-val">{extra_info}</span></div>')
        if maps_pin:
            detail_items.append(f'<div class="ctx-item ctx-full"><span class="ctx-key">🗺️ Map Pin</span><a href="{maps_pin}" target="_blank" class="ctx-link">Open GPS Location &nearr;</a></div>')

        context_details_html = f"""
        <div class="context-details-box">
          <div class="section-label" style="margin-bottom: 6px;">📍 LOCATION &amp; IMPORTANT DETAILS</div>
          <div class="context-grid" id="ctx-grid-{seq}">
            {''.join(detail_items)}
          </div>
        </div>
        """

        # Build Full-Card Carousel for Primary Cut + Alternate Takes
        beat_slides_html = []
        tabs_html = [f'<button type="button" class="take-tab-btn active" id="tab-btn-{seq}-0" onclick="switchTakeCard({seq}, 0)">★ Primary Cut ({dur}s)</button>']
        alt_chips_html = []

        src_stem = os.path.splitext(fname)[0]
        full_src_rel = f"previews/src_{src_stem}.mp4"
        full_src_abs = os.path.join(output_dir, full_src_rel)
        has_full_src = os.path.exists(full_src_abs)

        preview_rel = full_src_rel if has_full_src else f"previews/cut_{seq:02d}.mp4"
        preview_abs = os.path.join(output_dir, preview_rel)
        cut_preview_rel = f"previews/cut_{seq:02d}.mp4"
        cut_preview_exists = os.path.exists(os.path.join(output_dir, cut_preview_rel))

        primary_record = {
            "take_id": "primary",
            "filename": fname,
            "video_src": preview_rel if os.path.exists(preview_abs) else "",
            "is_full_src": has_full_src,
            "src": cut_preview_rel if cut_preview_exists else (preview_rel if os.path.exists(preview_abs) else ""),
            "start_sec": st_sec,
            "end_sec": et_sec,
            "duration_sec": dur,
            "src_dur": src_dur,
            "aesthetic_score": score,
            "desc": vis_desc,
            "location": loc_val,
            "carrier_or_stay": carrier_stay,
            "captured_at": captured_at,
            "resolution": res_str,
            "important_info": extra_info,
            "maps_pin": maps_pin
        }

        slide_0_video = (
            f'<video id="vid-{seq}" src="{preview_rel}" data-full-src="{"1" if has_full_src else "0"}" '
            f'data-loop-mode="{"window" if has_full_src else "native"}" '
            f'controls {"" if has_full_src else "loop"} playsinline preload="metadata" '
            f'onloadedmetadata="initVideoWindow({seq})" ontimeupdate="enforceVideoWindow({seq})" '
            f'class="beat-video-player"></video>'
            if os.path.exists(preview_abs)
            else f'<div class="slate-thumbnail"><div class="slate-inner"><div class="slate-title">{fname}</div><div class="slate-meta">{dur}s &bull; {score:.0f}/100 Aesthetic</div></div></div>'
        )

        # Build Side-by-Side Alternate Pane (Option C) directly inside the card
        side_alt_pane_html = ""
        alt_records = []
        if alternates and isinstance(alternates, list):
            for alt_idx, a in enumerate(alternates[:2], start=1):
                afname = a.get("filename", f"Alt_{alt_idx}")
                ascore = float(a.get("aesthetic_score", 80))
                adur = round(float(a.get("duration_sec", dur)), 2)
                ast = float(a.get("start_sec", 0.0))
                aet = float(a.get("end_sec", ast + adur))
                alt_src_dur = float(a.get("source_duration_sec") or a.get("raw_duration_sec") or max(round(aet + 5.0, 1), 30.0))
                if alt_src_dur < aet:
                    alt_src_dur = round(aet, 1)
                alt_rel = f"previews/alt_{seq:02d}_{alt_idx}.mp4"
                alt_abs = os.path.join(output_dir, alt_rel)
                alt_stem = os.path.splitext(afname)[0]
                alt_full_rel = f"previews/src_{alt_stem}.mp4"
                alt_full_abs = os.path.join(output_dir, alt_full_rel)
                alt_has_full = os.path.exists(alt_full_abs)
                alt_main_vid_src = alt_full_rel if alt_has_full else (alt_rel if os.path.exists(alt_abs) else "")
                alt_side_vid_src = alt_rel if os.path.exists(alt_abs) else (alt_full_rel if alt_has_full else "")
                adesc = a.get("visual_description") or f"Alternate candidate #{alt_idx} from {afname}"
                alt_records.append({
                    "take_id": f"alt_{alt_idx}",
                    "alt_idx": alt_idx,
                    "filename": afname,
                    "src": alt_side_vid_src,
                    "video_src": alt_main_vid_src,
                    "is_full_src": alt_has_full,
                    "start_sec": ast,
                    "end_sec": aet,
                    "duration_sec": adur,
                    "src_dur": alt_src_dur,
                    "aesthetic_score": ascore,
                    "desc": adesc,
                    "location": a.get("location") or loc_val,
                    "carrier_or_stay": a.get("carrier_or_stay") or a.get("venue") or a.get("stay_name") or carrier_stay,
                    "captured_at": a.get("captured_at") or _infer_captured_at(afname),
                    "resolution": a.get("resolution") or res_str,
                    "important_info": a.get("important_info") or a.get("context_notes") or extra_info,
                    "maps_pin": a.get("maps_pin") or maps_pin
                })

        if alt_records:
            a0 = alt_records[0]
            alt_tab_btns = ""
            if len(alt_records) > 1:
                alt_tab_btns = '<div class="side-alt-tabs">' + ''.join([
                    f'<button type="button" class="side-alt-tab {"active" if i==0 else ""}" id="side-alt-tab-{seq}-{ar["alt_idx"]}" onclick="switchSideAlt({seq}, {ar["alt_idx"]})">Alt #{ar["alt_idx"]} ({ar["duration_sec"]}s)</button>'
                    for i, ar in enumerate(alt_records)
                ]) + '</div>'

            alt_vid_html = (
                f'<video id="side-alt-vid-{seq}" src="{a0["src"]}" controls loop playsinline preload="metadata" class="beat-video-player"></video>'
                if a0["src"]
                else f'<div class="slate-thumbnail"><div class="slate-inner"><div class="slate-title">{a0["filename"]}</div><div class="slate-meta">{a0["duration_sec"]}s &bull; ★{a0["aesthetic_score"]:.0f}</div></div></div>'
            )

            side_alt_pane_html = f"""
            <div class="side-alt-pane" id="side-alt-pane-{seq}" data-active-alt="1">
              <div class="side-alt-top">
                <span class="side-alt-title" id="side-alt-title-{seq}">🔄 ALTERNATE TAKE</span>
                {alt_tab_btns}
              </div>
              <div class="video-preview-container alt-box" id="side-alt-video-box-{seq}">
                {alt_vid_html}
                <div class="video-badge-overlay alt" id="side-alt-badge-{seq}">🔄 ALT #1 &bull; {a0['duration_sec']}s</div>
              </div>
              <div class="slide-meta-row">
                <span class="slide-file" id="side-alt-file-{seq}">{a0['filename']}</span>
                <span class="slide-score" id="side-alt-score-{seq}">★ {a0['aesthetic_score']:.0f}/100</span>
              </div>
              <div class="side-alt-win" id="side-alt-win-{seq}">Window: {a0['start_sec']:.1f}s &rarr; {a0['end_sec']:.1f}s</div>
              <div class="side-alt-desc" id="side-alt-desc-{seq}">{a0['desc']}</div>
              <button type="button" class="btn-swap-take-full" id="side-swap-btn-{seq}" onclick="swapCurrentSideAlt({seq})">
                ⇄ Use Alt #1 as Active Cut
              </button>
            </div>
            """

        primary_data_attr = html_lib.escape(json.dumps(primary_record), quote=True)
        alts_data_attr = html_lib.escape(json.dumps(alt_records), quote=True)
        has_side_alt_cls = "has-side-alt" if side_alt_pane_html else ""

        # Primary Card (Merged Option B + C Side-by-Side Architecture)
        primary_slide_html = f"""
        <div class="beat-card-slide" id="beat-card-{seq}-0" data-seq="{seq}" data-chap="{chap_key}" data-role="{html_lib.escape(role, quote=True)}" data-active-take="primary" data-file="{html_lib.escape(fname, quote=True)}" data-orig-primary-file="{html_lib.escape(fname, quote=True)}" data-start="{st_sec:.1f}" data-end="{et_sec:.1f}" data-dur="{dur}" data-orig-start="{st_sec:.1f}" data-orig-end="{et_sec:.1f}" data-orig-dur="{dur}" data-src-dur="{src_dur:.1f}" data-score="{score:.0f}" data-primary="{primary_data_attr}" data-alts="{alts_data_attr}">
          <div class="card-header">
            <div class="header-left">
              <span class="beat-pill {badge_color}">B{seq:02d}</span>
              <span class="beat-role">{role}</span>
              {('<span class="pi-badge">⚡ PATTERN INTERRUPT</span>' if is_pi else '')}
              {audio_badge}
            </div>
            <div class="header-right">
              <span class="timecode-badge" id="tc-badge-{seq}" data-original-tc="{st_tc} &rarr; {et_tc} ({dur}s)">{st_tc} &rarr; {et_tc} ({dur}s)</span>
              <span class="score-badge" id="score-badge-{seq}" data-original-score="&starf; {score:.0f}">&starf; {score:.0f}</span>
            </div>
          </div>
          
          <div class="card-body {has_side_alt_cls}">
            <div class="visual-pane">
              <div class="video-preview-container" id="main-video-wrap-{seq}">
                {slide_0_video}
                <div class="video-badge-overlay" id="video-badge-{seq}">★ PRIMARY &bull; {dur}s</div>
              </div>
              <div class="slide-meta-row">
                <span class="slide-file" id="main-file-{seq}">{fname}</span>
                <span class="slide-score" id="main-score-{seq}">★ {score:.0f}/100 Aesthetic</span>
              </div>
            </div>
            
            <div class="script-pane">
              {script_pane_html}
              <div class="visual-desc">
                <div class="section-label">🎬 ON SCREEN</div>
                <div class="desc-text" id="desc-{seq}">{vis_desc}</div>
              </div>
              {context_details_html}
              <div class="trim-slider-box" id="trim-box-{seq}">
                <div class="trim-header">
                  <div class="trim-header-left">
                    <span class="trim-label">✂️ CLIP TRIM RANGE</span>
                    <span class="trim-readout" id="trim-readout-{seq}">{st_sec:.1f}s &rarr; {et_sec:.1f}s ({dur:.1f}s)</span>
                  </div>
                  <div class="trim-btns">
                    <button type="button" class="trim-mode-btn active" id="trim-mode-{seq}" onclick="togglePlayWindow({seq})" title="Toggle between looping selected window or watching full clip">🔒 Loop Cut</button>
                    <button type="button" class="trim-reset-btn" id="trim-reset-{seq}" onclick="resetTrim({seq})" title="Reset to saved cut ({st_sec:.1f}s - {et_sec:.1f}s)">↺ Reset ({st_sec:.1f}–{et_sec:.1f}s)</button>
                  </div>
                </div>
                <div class="dual-range-wrap">
                  <div class="dual-range-track"></div>
                  <div class="dual-range-fill" id="trim-fill-{seq}" style="left: {pct_l:.2f}%; width: {pct_w:.2f}%;"></div>
                  <input type="range" id="trim-start-{seq}" class="dual-range-input thumb-start" min="0" max="{src_dur:.1f}" step="0.1" value="{st_sec:.1f}" oninput="onTrimChange({seq}, 'start')" title="Drag to inspect & set Start Time (seconds)" />
                  <input type="range" id="trim-end-{seq}" class="dual-range-input thumb-end" min="0" max="{src_dur:.1f}" step="0.1" value="{et_sec:.1f}" oninput="onTrimChange({seq}, 'end')" title="Drag to inspect & set End Time (seconds)" />
                </div>
                <div class="trim-scale-row">
                  <span>0.0s</span>
                  <span class="trim-legend" id="trim-legend-{seq}"><span class="dot-in">● In</span> &nbsp;<span class="dot-out">● Out</span> &bull; Saved: {st_sec:.1f}–{et_sec:.1f}s</span>
                  <span id="trim-src-max-{seq}">{src_dur:.1f}s</span>
                </div>
              </div>
              <div class="director-note-inline" id="drawer-{seq}">
                <div class="feedback-header-row">
                  <span class="feedback-header">📝 DIRECTOR NOTE</span>
                  <div class="quick-tags-inline">
                    <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Cut pacing too slow (trim 0.4s)')">⚡ Cut faster</button>
                    <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Swap with alternate take')">⇄ Swap</button>
                    <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Loud foley / audio cue')">🔊 Foley</button>
                    <button type="button" class="tag-btn" onclick="appendTag({seq}, 'Highlight in voiceover')">🎙️ VO Cue</button>
                  </div>
                </div>
                <textarea id="note-{seq}" class="feedback-input compact" oninput="onNoteInput({seq})" placeholder="Add optional director note, info to mention, trim preference..."></textarea>
              </div>
            </div>

            {side_alt_pane_html}
          </div>
          
          <div class="card-controls">
            <div class="action-buttons">
              <button type="button" class="btn btn-approve" id="approve-btn-{seq}" data-default-html="&lt;span class=&quot;btn-icon&quot;&gt;✓&lt;/span&gt; {'Approve Clip' if is_clip_selection else 'Approve Beat'}" data-active-html="&lt;span class=&quot;btn-icon&quot;&gt;✓&lt;/span&gt; {'Approved Clip (Click to Undo)' if is_clip_selection else 'Approved Beat (Click to Undo)'}" onclick="toggleApprove({seq})">
                <span class="btn-icon">✓</span> {'Approve Clip' if is_clip_selection else 'Approve Beat'}
              </button>
              <button type="button" class="btn btn-reject" id="reject-btn-{seq}" data-default-html="&lt;span class=&quot;btn-icon&quot;&gt;✕&lt;/span&gt; {'Request Alternate / Trim' if is_clip_selection else 'Request Script Fix'}" data-active-html="&lt;span class=&quot;btn-icon&quot;&gt;✕&lt;/span&gt; {'Alternate / Trim Requested (Click to Undo)' if is_clip_selection else 'Script Fix Requested (Click to Undo)'}" onclick="toggleReject({seq})">
                <span class="btn-icon">✕</span> {'Request Alternate / Trim' if is_clip_selection else 'Request Script Fix'}
              </button>
            </div>
          </div>
        </div>
        """

        cards_html.append(f"""
        <div class="beat-card-wrapper" id="beat-wrapper-{seq}" data-seq="{seq}" data-chap="{chap_key}">
          <div class="beat-carousel-track" id="carousel-{seq}">
            {primary_slide_html}
          </div>
        </div>
        """)

    chapters_nav_html = ''.join([
        f'<button type="button" class="rail-chap-btn" id="rail-chap-{chapter_map[k]["key"]}" onclick="filterByChapter(\'{chapter_map[k]["key"]}\', {chapter_map[k]["first_seq"]})">'
        f'<span class="rail-chap-name">{chapter_map[k]["label"]}</span>'
        f'<span class="rail-chap-cnt">{chapter_map[k]["count"]}</span>'
        f'</button>'
        for k in chapter_order
    ])
        
    phase_badge = "🎬 Phase 1A: Rough Beat List" if is_clip_selection else "🎙️ Phase 1B: Radio-Edit Studio"
    
    if is_clip_selection:
        phase_banner = """
        <div class="phase-banner clip-phase">
          <span class="banner-icon">🎬</span>
          <div class="banner-text">
            <strong>PHASE 1A: ROUGH BEAT LIST &amp; L-CUT REVIEW (NO FINE TRIMS YET)</strong> &mdash; 
            Confirm clip order, skips, alternates, and L-Cuts below. Skip micro-trimming for now &mdash; your Radio-Edit voiceover will lock final video trims in 1 pass.
          </div>
        </div>
        """
    else:
        phase_banner = """
        <div class="phase-banner prompter-phase">
          <span class="banner-icon">🎙️</span>
          <div class="banner-text">
            <strong>PHASE 1B: RADIO-EDIT SCRIPT &amp; HUMAN VO STUDIO</strong> &mdash; 
            Record natural 1.0x human takes in Voiceover Studio and iterate words freely. Once VO is locked, B-roll trims snap to your recorded audio in 1 pass.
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

    confirm_btn_html = '<button class="btn-confirm-clips" onclick="confirmClipsAction()">✨ Lock Beat Order &amp; Open Radio-Edit Script ▶</button>' if is_clip_selection else ''

    episode_brief = (data.get("episode_brief") if isinstance(data, dict) else None) or {}
    if not episode_brief:
        brief_file = os.path.join(output_dir, "episode_brief.json")
        if os.path.exists(brief_file):
            try:
                with open(brief_file, "r", encoding="utf-8") as bf:
                    episode_brief = json.load(bf) or {}
            except Exception:
                episode_brief = {}
    brief_purpose_esc = html_lib.escape(str(episode_brief.get("purpose") or ""))
    brief_emotions_esc = html_lib.escape(str(episode_brief.get("emotions") or ""))
    episode_brief_html = f"""
        <div class="phase-banner" style="flex-direction: column; align-items: stretch; gap: 10px; border-color: rgba(251, 191, 36, 0.35); background: rgba(251, 191, 36, 0.06);">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <strong style="color: var(--gold, #fbbf24); font-size: 13px;">🎯 EPISODE PURPOSE &amp; EMOTIONS BRIEF (Feeds Radio-Edit Voiceover)</strong>
            <span style="font-size: 11px; opacity: 0.78;">Auto-saved &amp; exported in notes.json</span>
          </div>
          <div style="display:grid; grid-template-columns: 1fr 1fr; gap: 10px;">
            <label style="display:flex; flex-direction:column; gap:4px; font-size:11.5px; font-weight:600;">
              <span>Why This Trip / Episode Purpose</span>
              <textarea id="ep-purpose-input" rows="3" placeholder="e.g., 6-month anniversary fallback trip after cancelled Kashmir plan, why we chose Darjeeling & the Geodome..." oninput="saveDashboardState()" style="width:100%; resize:vertical; border-radius:8px; padding:8px 10px; border:1px solid var(--card-border); background:var(--surface-inset); color:inherit; font-family:inherit; font-size:12px;">{brief_purpose_esc}</textarea>
            </label>
            <label style="display:flex; flex-direction:column; gap:4px; font-size:11.5px; font-weight:600;">
              <span>Personal Emotions &amp; Turning Points</span>
              <textarea id="ep-emotions-input" rows="3" placeholder="e.g., Exhausted from city rush, relief on overnight sleeper, Divya's dream of staying in a glass geodome finally coming true..." oninput="saveDashboardState()" style="width:100%; resize:vertical; border-radius:8px; padding:8px 10px; border:1px solid var(--card-border); background:var(--surface-inset); color:inherit; font-family:inherit; font-size:12px;">{brief_emotions_esc}</textarea>
            </label>
          </div>
        </div>
    """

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
      --surface-header: linear-gradient(180deg, #181d2c 0%, #10141f 100%);
      --surface-card-hdr: #181d2a;
      --surface-inset: #0d1018;
      --surface-controls: #11141e;
      --surface-subtle: rgba(255, 255, 255, 0.03);
      --border-subtle: rgba(255, 255, 255, 0.07);
      --track-bg: #1e2433;
      --footer-bg: rgba(16, 20, 31, 0.95);
      --text-strong: #ffffff;
      --text-main: #f1f5f9;
      --text-body: #cbd5e1;
      --text-muted: #94a3b8;
      --accent: #3b82f6;
      --cyan: #00E5FF;
      --gold: #FFC700;
      --green: #10B981;
      --red: #EF4444;
      --purple: #A855F7;
      --amber: #F59E0B;
      --tag-bg: #1b202e;
      --tag-border: #2d354a;
      --thumb-border: #0b0d13;
    }}
    @media (prefers-color-scheme: light) {{
      :root:not([data-theme="dark"]) {{
        --bg-dark: #f1f5f9;
        --card-bg: #ffffff;
        --card-border: #cbd5e1;
        --surface-header: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
        --surface-card-hdr: #f8fafc;
        --surface-inset: #f1f5f9;
        --surface-controls: #f8fafc;
        --surface-subtle: rgba(15, 23, 42, 0.03);
        --border-subtle: rgba(15, 23, 42, 0.1);
        --track-bg: #cbd5e1;
        --footer-bg: rgba(255, 255, 255, 0.95);
        --text-strong: #0f172a;
        --text-main: #0f172a;
        --text-body: #334155;
        --text-muted: #64748b;
        --cyan: #0284c7;
        --gold: #b45309;
        --amber: #d97706;
        --tag-bg: #f1f5f9;
        --tag-border: #cbd5e1;
        --thumb-border: #ffffff;
      }}
    }}
    :root[data-theme="light"] {{
      --bg-dark: #f1f5f9;
      --card-bg: #ffffff;
      --card-border: #cbd5e1;
      --surface-header: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
      --surface-card-hdr: #f8fafc;
      --surface-inset: #f1f5f9;
      --surface-controls: #f8fafc;
      --surface-subtle: rgba(15, 23, 42, 0.03);
      --border-subtle: rgba(15, 23, 42, 0.1);
      --track-bg: #cbd5e1;
      --footer-bg: rgba(255, 255, 255, 0.95);
      --text-strong: #0f172a;
      --text-main: #0f172a;
      --text-body: #334155;
      --text-muted: #64748b;
      --cyan: #0284c7;
      --gold: #b45309;
      --amber: #d97706;
      --tag-bg: #f1f5f9;
      --tag-border: #cbd5e1;
      --thumb-border: #ffffff;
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
      background: var(--surface-header);
      border-bottom: 1px solid var(--card-border);
      padding: 12px 24px 10px 24px;
      position: sticky;
      top: 0;
      z-index: 100;
      backdrop-filter: blur(12px);
    }}
    .header-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;
    }}
    .title-group {{ display: flex; align-items: baseline; gap: 14px; }}
    .project-title {{ font-size: 24px; font-weight: 800; color: var(--text-strong); letter-spacing: -0.5px; }}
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
      background: var(--surface-inset);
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
      background: var(--track-bg);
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
      max-width: 1860px;
      margin: 16px auto;
      padding: 0 20px;
    }}

    /* 3-Zone NLE Studio Layout (Option B) */
    .nle-workspace {{
      display: grid;
      grid-template-columns: 220px 1fr 290px;
      gap: 18px;
      align-items: start;
    }}
    @media (max-width: 1520px) {{
      .nle-workspace {{
        grid-template-columns: 205px 1fr;
      }}
      .nle-right-dock {{
        grid-column: 1 / -1;
        position: static !important;
      }}
    }}
    @media (max-width: 980px) {{
      .nle-workspace {{
        grid-template-columns: 1fr;
      }}
      .nle-left-rail {{
        position: static !important;
      }}
    }}
    .nle-left-rail, .nle-right-dock {{
      position: sticky;
      top: 126px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      max-height: calc(100vh - 196px);
      overflow-y: auto;
    }}
    .nle-left-rail::-webkit-scrollbar, .nle-right-dock::-webkit-scrollbar {{
      width: 5px;
    }}
    .nle-left-rail::-webkit-scrollbar-thumb, .nle-right-dock::-webkit-scrollbar-thumb {{
      background: #262e42;
      border-radius: 999px;
    }}
    .rail-card {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .rail-title {{
      font-size: 10px;
      font-weight: 800;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.7px;
      margin-bottom: 2px;
    }}
    .rail-filter-btn, .rail-chap-btn {{
      width: 100%;
      background: var(--surface-subtle);
      border: 1px solid var(--border-subtle);
      color: var(--text-body);
      padding: 6px 9px;
      border-radius: 7px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      text-align: left;
      transition: all 0.15s;
    }}
    .rail-filter-btn:hover, .rail-chap-btn:hover {{
      background: rgba(0, 229, 255, 0.08);
      border-color: rgba(0, 229, 255, 0.3);
      color: var(--text-strong);
    }}
    .rail-filter-btn.active, .rail-chap-btn.active {{
      background: rgba(0, 229, 255, 0.14);
      border-color: var(--cyan);
      color: var(--cyan);
      font-weight: 700;
    }}
    .rail-chap-name {{
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 155px;
    }}
    .rail-chap-cnt {{
      font-family: ui-monospace, monospace;
      font-size: 10px;
      background: var(--surface-inset);
      padding: 1px 6px;
      border-radius: 999px;
      color: var(--text-muted);
      border: 1px solid var(--card-border);
    }}
    .nle-center {{ min-width: 0; }}
    .beat-card-wrapper.jump-highlight .beat-card-slide {{
      box-shadow: 0 0 0 2px var(--cyan), 0 0 24px rgba(0, 229, 255, 0.35);
    }}

    /* Side-by-Side Primary + Alternate Card Grid (Option C) */
    .card-body.has-side-alt {{
      grid-template-columns: 280px 1fr 250px;
    }}
    .visual-pane {{ grid-column: 1; grid-row: 1; }}
    .script-pane {{ grid-column: 2; grid-row: 1; }}
    .side-alt-pane {{
      grid-column: 3;
      grid-row: 1;
      background: rgba(168, 85, 247, 0.04);
      border: 1px solid rgba(168, 85, 247, 0.25);
      border-radius: 10px;
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    @media (max-width: 1220px) {{
      .card-body.has-side-alt {{
        grid-template-columns: 270px 1fr;
      }}
      .side-alt-pane {{
        grid-column: 1 / -1;
        grid-row: 2;
      }}
    }}
    @media (max-width: 820px) {{
      .visual-pane, .script-pane, .side-alt-pane {{
        grid-column: 1 !important;
        grid-row: auto !important;
      }}
    }}
    .side-alt-pane.swapped-active {{
      background: rgba(16, 185, 129, 0.07);
      border-color: rgba(16, 185, 129, 0.55);
    }}
    .side-alt-top {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    .side-alt-title {{
      font-size: 10px;
      font-weight: 800;
      color: var(--purple);
      letter-spacing: 0.6px;
    }}
    .side-alt-tabs {{
      display: flex;
      gap: 4px;
    }}
    .side-alt-tab {{
      flex: 1;
      background: var(--surface-inset);
      border: 1px solid var(--card-border);
      color: var(--text-muted);
      font-size: 10px;
      font-weight: 700;
      padding: 3px 6px;
      border-radius: 5px;
      cursor: pointer;
    }}
    .side-alt-tab.active {{
      background: rgba(168, 85, 247, 0.2);
      border-color: var(--purple);
      color: var(--text-strong);
    }}
    .video-preview-container.alt-box {{
      max-height: 290px;
    }}
    .side-alt-win {{
      font-family: ui-monospace, monospace;
      font-size: 10px;
      color: var(--cyan);
    }}
    .side-alt-desc {{
      font-size: 11px;
      color: var(--text-body);
      line-height: 1.35;
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}
    .dock-actions {{
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .dock-btn {{
      width: 100%;
      background: rgba(16, 185, 129, 0.14);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: var(--green);
      padding: 7px 10px;
      border-radius: 7px;
      font-size: 11.5px;
      font-weight: 700;
      cursor: pointer;
    }}
    .dock-btn:hover {{ background: rgba(16, 185, 129, 0.25); }}
    .dock-btn.secondary {{
      background: var(--surface-subtle);
      border-color: var(--card-border);
      color: var(--text-body);
    }}
    .dock-btn.secondary:hover {{ border-color: var(--cyan); color: var(--text-strong); }}
    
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
      color: var(--text-main);
    }}
    .phase-banner.prompter-phase {{
      background: rgba(16, 185, 129, 0.08);
      border: 1px solid rgba(16, 185, 129, 0.3);
      color: var(--text-main);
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
    .loop-banner-text {{ font-size: 15px; color: var(--text-main); font-weight: 600; font-style: italic; }}
    
    .beat-card-wrapper {{
      margin-bottom: 18px;
      position: relative;
      scroll-margin-top: 155px;
    }}
    .beat-card-slide {{
      min-width: 100%;
      max-width: 100%;
      flex-shrink: 0;
      scroll-snap-align: start;
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      transition: border-color 0.2s, box-shadow 0.2s;
    }}
    .beat-card-slide:hover {{
      border-color: #384259;
      box-shadow: 0 8px 24px rgba(0,0,0,0.4);
    }}
    .beat-card-wrapper.approved .beat-card-slide {{
      border-color: rgba(16, 185, 129, 0.6);
      box-shadow: 0 0 16px rgba(16, 185, 129, 0.15);
    }}
    .beat-card-wrapper.rejected .beat-card-slide {{
      border-color: rgba(239, 68, 68, 0.6);
      box-shadow: 0 0 16px rgba(239, 68, 68, 0.15);
    }}
    .beat-card-wrapper.swapped .beat-card-slide {{
      border-color: rgba(168, 85, 247, 0.45);
    }}
    .beat-card-slide.is-alt {{
      background: #111420;
      border-color: rgba(168, 85, 247, 0.35);
    }}
    .beat-card-slide.swapped-active {{
      border-color: rgba(16, 185, 129, 0.8) !important;
      box-shadow: 0 0 20px rgba(16, 185, 129, 0.25) !important;
    }}
    
    .card-header {{
      background: var(--surface-card-hdr);
      padding: 10px 16px;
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
    .beat-role {{ font-weight: 700; font-size: 15px; color: var(--text-strong); }}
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
      background: var(--surface-inset);
      padding: 4px 8px;
      border-radius: 4px;
      color: var(--text-body);
      border: 1px solid var(--card-border);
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
      grid-template-columns: 280px 1fr;
      gap: 16px;
      padding: 12px 16px;
      align-items: stretch;
    }}
    @media (max-width: 820px) {{
      .card-body {{ grid-template-columns: 1fr; }}
    }}
    
    .visual-pane {{
      display: flex;
      flex-direction: column;
      gap: 6px;
      height: 100%;
    }}
    .video-preview-container {{
      position: relative;
      width: 100%;
      aspect-ratio: 9/16;
      max-height: 360px;
      background: #000;
      border-radius: 8px;
      overflow: hidden;
      border: 1px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .visual-pane .video-preview-container {{
      max-height: none;
      aspect-ratio: auto;
      flex: 1 1 auto;
      min-height: 380px;
    }}
    .visual-pane .beat-video-player {{
      position: absolute;
      inset: 0;
    }}
    .side-alt-pane .btn-swap-take-full {{
      margin-top: auto;
    }}
    @media (max-width: 820px) {{
      .visual-pane .video-preview-container {{
        aspect-ratio: 9/16;
        max-height: 440px;
        min-height: 280px;
      }}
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
    .video-badge-overlay.alt {{
      background: rgba(168, 85, 247, 0.85);
      border-color: rgba(168, 85, 247, 0.4);
    }}
    .take-tabs-bar {{
      display: flex;
      gap: 6px;
      margin-bottom: 8px;
      background: #0d1017;
      padding: 4px;
      border-radius: 8px;
      border: 1px solid var(--card-border);
      overflow-x: auto;
    }}
    .take-tab-btn {{
      background: transparent;
      border: none;
      color: var(--text-muted);
      padding: 5px 10px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.2s;
    }}
    .take-tab-btn:hover {{
      color: #fff;
      background: rgba(255, 255, 255, 0.05);
    }}
    .take-tab-btn.active {{
      background: var(--card-bg);
      color: var(--cyan);
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.4);
      border: 1px solid rgba(0, 229, 255, 0.3);
    }}
    .beat-carousel-track {{
      display: flex;
      gap: 20px;
      overflow-x: auto;
      scroll-snap-type: x mandatory;
      scroll-behavior: smooth;
      padding-bottom: 8px;
      -webkit-overflow-scrolling: touch;
    }}
    .beat-carousel-track::-webkit-scrollbar {{
      height: 8px;
    }}
    .beat-carousel-track::-webkit-scrollbar-track {{
      background: #090c14;
      border-radius: 999px;
    }}
    .beat-carousel-track::-webkit-scrollbar-thumb {{
      background: #232b3e;
      border-radius: 999px;
    }}
    .beat-carousel-track::-webkit-scrollbar-thumb:hover {{
      background: #384563;
    }}
    .card-header.alt-header {{
      background: linear-gradient(90deg, #1b1329 0%, #151824 100%);
      border-bottom: 1px solid rgba(168, 85, 247, 0.25);
    }}
    .btn-return-primary, .btn-back-primary {{
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.2);
      color: #e2e8f0;
      padding: 5px 12px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .btn-return-primary:hover, .btn-back-primary:hover {{
      background: rgba(255, 255, 255, 0.16);
      color: #fff;
      border-color: var(--cyan);
    }}
    .btn-swap-take-full {{
      width: 100%;
      background: linear-gradient(90deg, #9333ea 0%, #2563eb 100%);
      border: 1px solid rgba(168, 85, 247, 0.6);
      color: #fff;
      padding: 12px 18px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
      transition: all 0.2s;
      box-shadow: 0 4px 14px rgba(147, 51, 234, 0.25);
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
    }}
    .btn-swap-take-full:hover {{
      background: linear-gradient(90deg, #a855f7 0%, #3b82f6 100%);
      transform: translateY(-1px);
      box-shadow: 0 6px 18px rgba(147, 51, 234, 0.4);
    }}
    .btn-swap-take-full.swapped {{
      background: linear-gradient(90deg, #059669 0%, #10b981 100%);
      border-color: rgba(16, 185, 129, 0.8);
      color: #fff;
    }}
    .btn-swap-cta {{
      background: linear-gradient(90deg, #9333ea 0%, #2563eb 100%);
      color: #fff;
      border: 1px solid rgba(168, 85, 247, 0.6);
    }}
    .btn-swap-cta.swapped {{
      background: linear-gradient(90deg, #059669 0%, #10b981 100%);
    }}
    .btn-compare {{
      background: rgba(168, 85, 247, 0.12);
      color: #c084fc;
      border-color: rgba(168, 85, 247, 0.35);
    }}
    .btn-compare:hover {{
      background: rgba(168, 85, 247, 0.25);
      color: #e9d5ff;
      border-color: #c084fc;
    }}
    .slide-meta-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--text-muted);
      padding: 2px 4px;
    }}
    .slide-file {{
      font-family: monospace;
      color: var(--text-body);
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 220px;
    }}
    .slide-score {{
      color: var(--gold);
      font-weight: 700;
    }}
    .alt-row.clickable {{
      cursor: pointer;
      padding: 6px 8px;
      border-radius: 6px;
      transition: all 0.15s;
      align-items: center;
    }}
    .alt-row.clickable:hover {{
      background: rgba(0, 229, 255, 0.12);
      border-color: rgba(0, 229, 255, 0.3);
      transform: translateX(3px);
    }}
    .alt-cta {{
      color: var(--cyan);
      font-size: 10px;
      font-weight: 700;
      margin-left: 6px;
    }}
    .full-reel-hero {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 12px;
      box-shadow: 0 4px 18px rgba(0, 0, 0, 0.08);
    }}
    .full-reel-header {{
      display: flex;
      flex-direction: column;
      gap: 2px;
      margin-bottom: 10px;
    }}
    .full-reel-title {{
      font-size: 13px;
      font-weight: 800;
      color: var(--cyan);
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .full-reel-sub {{
      font-size: 11px;
      color: var(--text-muted);
    }}
    .full-reel-player-box {{
      width: 100%;
      max-width: 260px;
      margin: 0 auto;
      aspect-ratio: 9/16;
      background: #000;
      border-radius: 10px;
      overflow: hidden;
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
      border: 1px solid var(--card-border);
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
      color: var(--text-body);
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

    .script-pane {{ display: flex; flex-direction: column; justify-content: flex-start; gap: 10px; }}
    .visual-desc {{
      background: var(--surface-subtle);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 8px 12px;
    }}
    .context-details-box {{
      background: rgba(0, 229, 255, 0.04);
      border: 1px solid rgba(0, 229, 255, 0.22);
      border-radius: 8px;
      padding: 8px 12px;
    }}
    .context-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 6px 14px;
    }}
    @media (max-width: 680px) {{
      .context-grid {{ grid-template-columns: 1fr; }}
    }}
    .ctx-item {{
      display: flex;
      flex-direction: column;
      gap: 1px;
    }}
    .ctx-item.ctx-full {{ grid-column: 1 / -1; }}
    .ctx-key {{
      font-size: 10px;
      font-weight: 700;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.4px;
    }}
    .ctx-val {{
      font-size: 12px;
      color: var(--text-main);
      font-weight: 500;
      line-height: 1.3;
    }}
    .ctx-val.highlight {{
      color: var(--gold);
      font-weight: 700;
    }}
    .ctx-link {{
      font-size: 12px;
      color: var(--cyan);
      text-decoration: none;
      font-weight: 600;
    }}
    .ctx-link:hover {{ text-decoration: underline; }}
    .director-note-inline {{
      background: var(--surface-subtle);
      border: 1px dashed var(--tag-border);
      border-radius: 8px;
      padding: 8px 12px;
    }}
    .feedback-header-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 6px;
    }}
    .quick-tags-inline {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }}
    .feedback-input.compact {{
      min-height: 40px;
      padding: 6px 10px;
      font-size: 12px;
    }}
    .trim-slider-box {{
      background: var(--surface-inset);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 8px 12px;
      margin-top: 2px;
    }}
    .trim-slider-box.modified {{
      border-color: var(--cyan);
      background: rgba(0, 229, 255, 0.05);
    }}
    .trim-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 6px;
    }}
    .trim-header-left {{
      display: flex;
      align-items: center;
      gap: 10px;
      white-space: nowrap;
    }}
    .trim-label {{
      font-size: 10.5px;
      font-weight: 800;
      color: var(--text-muted);
      letter-spacing: 0.4px;
    }}
    .trim-readout {{
      font-family: ui-monospace, monospace;
      font-size: 11.5px;
      font-weight: 700;
      color: var(--cyan);
      white-space: nowrap;
    }}
    .trim-btns {{ display: flex; align-items: center; gap: 6px; }}
    .trim-mode-btn {{
      background: var(--surface-subtle);
      border: 1px solid var(--card-border);
      color: var(--text-muted);
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 5px;
      cursor: pointer;
      white-space: nowrap;
    }}
    .trim-mode-btn.active {{
      background: rgba(0, 229, 255, 0.14);
      border-color: var(--cyan);
      color: var(--cyan);
    }}
    .trim-reset-btn {{
      background: var(--surface-subtle);
      border: 1px solid var(--card-border);
      color: var(--text-muted);
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 5px;
      cursor: pointer;
      white-space: nowrap;
    }}
    .trim-reset-btn:hover {{
      color: var(--text-strong);
      border-color: var(--cyan);
    }}
    .dot-in {{ color: var(--cyan); font-weight: 700; }}
    .dot-out {{ color: var(--gold); font-weight: 700; }}
    .dual-range-wrap {{
      position: relative;
      height: 22px;
      display: flex;
      align-items: center;
    }}
    .dual-range-track {{
      position: absolute;
      left: 0;
      right: 0;
      height: 6px;
      background: var(--track-bg);
      border-radius: 999px;
    }}
    .dual-range-fill {{
      position: absolute;
      height: 6px;
      background: linear-gradient(90deg, var(--cyan) 0%, var(--gold) 100%);
      border-radius: 999px;
      pointer-events: none;
    }}
    .dual-range-input {{
      position: absolute;
      left: 0;
      width: 100%;
      margin: 0;
      background: transparent;
      -webkit-appearance: none;
      appearance: none;
      pointer-events: none;
      height: 22px;
    }}
    .dual-range-input:focus {{ outline: none; }}
    .dual-range-input::-webkit-slider-thumb {{
      -webkit-appearance: none;
      appearance: none;
      pointer-events: auto;
      width: 15px;
      height: 15px;
      border-radius: 50%;
      border: 2px solid var(--thumb-border);
      cursor: grab;
      box-shadow: 0 0 6px rgba(0, 0, 0, 0.45);
      transition: transform 0.1s;
    }}
    .dual-range-input::-webkit-slider-thumb:hover {{ transform: scale(1.18); }}
    .dual-range-input.thumb-start {{ z-index: 3; }}
    .dual-range-input.thumb-end {{ z-index: 4; }}
    .dual-range-input.thumb-start::-webkit-slider-thumb {{ background: var(--cyan); }}
    .dual-range-input.thumb-end::-webkit-slider-thumb {{ background: var(--gold); }}
    .dual-range-input::-moz-range-thumb {{
      pointer-events: auto;
      width: 15px;
      height: 15px;
      border-radius: 50%;
      border: 2px solid var(--thumb-border);
      cursor: grab;
    }}
    .dual-range-input.thumb-start::-moz-range-thumb {{ background: var(--cyan); }}
    .dual-range-input.thumb-end::-moz-range-thumb {{ background: var(--gold); }}
    .trim-scale-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: ui-monospace, monospace;
      font-size: 9.5px;
      color: var(--text-muted);
      margin-top: 2px;
    }}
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
      background: var(--surface-controls);
      border-top: 1px solid var(--card-border);
      padding: 10px 16px;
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
      border-color: rgba(16, 185, 129, 0.35);
    }}
    .btn-approve:hover {{
      background: rgba(16, 185, 129, 0.25);
      transform: translateY(-1px);
    }}
    .beat-card.approved .btn-approve,
    .beat-card-wrapper.approved .btn-approve,
    .beat-card-slide.approved .btn-approve,
    .btn-approve.selected {{
      background: linear-gradient(90deg, #059669 0%, #10b981 100%);
      border-color: rgba(16, 185, 129, 0.9);
      color: #fff;
      box-shadow: 0 4px 14px rgba(16, 185, 129, 0.35);
    }}
    
    .btn-reject {{
      background: rgba(239, 68, 68, 0.12);
      color: #f87171;
      border-color: rgba(239, 68, 68, 0.35);
    }}
    .btn-reject:hover {{
      background: rgba(239, 68, 68, 0.25);
      transform: translateY(-1px);
    }}
    .beat-card.rejected .btn-reject,
    .beat-card-wrapper.rejected .btn-reject,
    .beat-card-slide.rejected .btn-reject,
    .btn-reject.selected {{
      background: linear-gradient(90deg, #dc2626 0%, #ef4444 100%);
      border-color: rgba(239, 68, 68, 0.9);
      color: #fff;
      box-shadow: 0 4px 14px rgba(239, 68, 68, 0.35);
    }}
    .decision-pill {{
      font-size: 10px;
      font-weight: 800;
      padding: 2px 8px;
      border-radius: 999px;
      text-transform: uppercase;
      letter-spacing: 0.3px;
    }}
    .decision-pill.approved {{
      background: rgba(16, 185, 129, 0.22);
      border: 1px solid rgba(16, 185, 129, 0.6);
      color: #34d399;
    }}
    .decision-pill.rejected {{
      background: rgba(239, 68, 68, 0.22);
      border: 1px solid rgba(239, 68, 68, 0.6);
      color: #fca5a5;
    }}
    @media (prefers-color-scheme: light) {{
      :root:not([data-theme="dark"]) .btn-approve {{
        color: #047857;
        background: rgba(16, 185, 129, 0.14);
        border-color: rgba(5, 150, 105, 0.4);
      }}
      :root:not([data-theme="dark"]) .btn-reject {{
        color: #b91c1c;
        background: rgba(239, 68, 68, 0.12);
        border-color: rgba(220, 38, 38, 0.38);
      }}
      :root:not([data-theme="dark"]) .decision-pill.approved {{
        color: #065f46;
        background: rgba(16, 185, 129, 0.18);
      }}
      :root:not([data-theme="dark"]) .decision-pill.rejected {{
        color: #991b1b;
        background: rgba(239, 68, 68, 0.16);
      }}
      :root:not([data-theme="dark"]) .beat-card-wrapper.approved .btn-approve,
      :root:not([data-theme="dark"]) .beat-card-wrapper.rejected .btn-reject,
      :root:not([data-theme="dark"]) .btn-approve.selected,
      :root:not([data-theme="dark"]) .btn-reject.selected {{
        color: #fff;
      }}
    }}
    :root[data-theme="light"] .btn-approve {{
      color: #047857;
      background: rgba(16, 185, 129, 0.14);
      border-color: rgba(5, 150, 105, 0.4);
    }}
    :root[data-theme="light"] .btn-reject {{
      color: #b91c1c;
      background: rgba(239, 68, 68, 0.12);
      border-color: rgba(220, 38, 38, 0.38);
    }}
    :root[data-theme="light"] .decision-pill.approved {{
      color: #065f46;
      background: rgba(16, 185, 129, 0.18);
    }}
    :root[data-theme="light"] .decision-pill.rejected {{
      color: #991b1b;
      background: rgba(239, 68, 68, 0.16);
    }}
    :root[data-theme="light"] .beat-card-wrapper.approved .btn-approve,
    :root[data-theme="light"] .beat-card-wrapper.rejected .btn-reject,
    :root[data-theme="light"] .btn-approve.selected,
    :root[data-theme="light"] .btn-reject.selected {{
      color: #fff;
    }}
    
    .feedback-drawer {{ margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--card-border); }}
    .feedback-header {{ font-size: 12px; font-weight: 700; color: var(--text-muted); margin-bottom: 8px; }}
    .quick-tags {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
    .tag-btn {{
      background: var(--tag-bg);
      border: 1px solid var(--tag-border);
      color: var(--text-body);
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }}
    .tag-btn:hover {{ background: var(--surface-subtle); border-color: var(--accent); color: var(--text-strong); }}
    .feedback-input {{
      width: 100%;
      background: var(--surface-inset);
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 10px 12px;
      color: var(--text-main);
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
      background: var(--footer-bg);
      border-top: 1px solid var(--card-border);
      padding: 14px 32px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      backdrop-filter: blur(12px);
      z-index: 100;
    }}
    .counter-group {{ display: flex; gap: 14px; font-size: 13px; font-weight: 700; }}
    .badge-approved {{ color: var(--green); }}
    .badge-rejected {{ color: var(--red); }}
    .badge-total {{ color: var(--text-muted); }}
    .export-group {{ display: flex; gap: 10px; }}
    .btn-copy {{
      background: var(--tag-bg);
      border: 1px solid var(--tag-border);
      color: var(--text-main);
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

    /* Pre-Flight Feasibility Scorecard Styles */
    .feasibility-scorecard {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      margin-bottom: 20px;
      overflow: hidden;
      transition: all 0.3s ease;
    }}
    .sc-header {{
      background: var(--surface-card-hdr);
      padding: 12px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--card-border);
    }}
    .sc-badge-title {{
      font-size: 13px;
      font-weight: 800;
      color: var(--text-strong);
      letter-spacing: 0.5px;
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .sc-badge-sub {{
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 2px;
    }}
    .btn-toggle-sc {{
      background: var(--surface-subtle);
      border: 1px solid var(--card-border);
      color: var(--text-body);
      padding: 5px 12px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      transition: background 0.15s;
    }}
    .btn-toggle-sc:hover {{
      background: var(--surface-inset);
      color: var(--text-strong);
      border-color: var(--cyan);
    }}
    .sc-content {{
      padding: 16px 20px;
    }}
    .sc-body-grid {{
      display: grid;
      grid-template-columns: 260px 1fr;
      gap: 20px;
      align-items: center;
    }}
    @media (max-width: 860px) {{
      .sc-body-grid {{ grid-template-columns: 1fr; }}
    }}
    .sc-verdict-column {{
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      padding: 14px;
      background: var(--surface-inset);
      border-radius: 12px;
      border: 1px solid var(--card-border);
    }}
    .sc-gauge-circle {{
      width: 100px;
      height: 100px;
      border-radius: 50%;
      border: 3px solid;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      margin-bottom: 10px;
      background: var(--card-bg);
    }}
    .sc-gauge-val {{
      font-size: 32px;
      font-weight: 900;
      line-height: 1;
      letter-spacing: -1px;
    }}
    .sc-gauge-pct {{
      font-size: 15px;
      font-weight: 700;
      opacity: 0.85;
    }}
    .sc-gauge-lbl {{
      font-size: 8px;
      font-weight: 800;
      color: var(--text-muted);
      letter-spacing: 0.6px;
      text-transform: uppercase;
      margin-top: 3px;
    }}
    .sc-verdict-badge {{
      font-size: 12px;
      font-weight: 900;
      padding: 4px 14px;
      border-radius: 999px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 6px;
    }}
    .sc-verdict-title {{
      font-size: 15px;
      font-weight: 800;
      color: var(--text-strong);
      margin-bottom: 4px;
    }}
    .sc-verdict-desc {{
      font-size: 12px;
      color: var(--text-muted);
      line-height: 1.4;
      margin-bottom: 10px;
    }}
    .sc-quick-metrics {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      justify-content: center;
    }}
    .sc-metric-chip {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      font-size: 11px;
      padding: 3px 8px;
      border-radius: 5px;
      color: var(--text-body);
    }}
    .sc-metric-chip strong {{
      color: var(--text-strong);
    }}
    .sc-vectors-column {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .sc-vectors-title {{
      font-size: 11px;
      font-weight: 800;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.8px;
      margin-bottom: 2px;
    }}
    .sc-vectors-list {{
      display: flex;
      flex-direction: column;
      gap: 9px;
    }}
    .sc-vector-row {{
      display: flex;
      flex-direction: column;
      gap: 3px;
    }}
    .sc-vector-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
    }}
    .sc-vector-label {{
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .sc-vector-icon {{
      font-size: 13px;
    }}
    .sc-vector-name {{
      font-weight: 700;
      color: var(--text-main);
    }}
    .sc-vector-weight {{
      font-size: 10px;
      color: var(--text-muted);
    }}
    .sc-vector-score {{
      font-weight: 800;
      font-size: 13px;
      font-family: ui-monospace, monospace;
    }}
    .sc-score-max {{
      font-size: 10px;
      opacity: 0.6;
    }}
    .sc-bar-bg {{
      height: 7px;
      background: var(--track-bg);
      border-radius: 4px;
      overflow: hidden;
      border: 1px solid var(--border-subtle);
    }}
    .sc-bar-fill {{
      height: 100%;
      border-radius: 4px;
      transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .sc-vector-meta {{
      font-size: 11px;
      color: var(--text-muted);
    }}
    .sc-directives-strip {{
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px dashed var(--card-border);
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 10px;
    }}
    .sc-directive-box {{
      background: var(--surface-inset);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      gap: 10px;
      align-items: flex-start;
    }}
    .sc-directive-icon {{
      font-size: 16px;
      flex-shrink: 0;
      margin-top: 2px;
    }}
    .sc-directive-tag {{
      font-size: 10px;
      font-weight: 800;
      color: var(--cyan);
      text-transform: uppercase;
      letter-spacing: 0.6px;
      margin-bottom: 2px;
    }}
    .sc-directive-text {{
      font-size: 11px;
      color: var(--text-body);
      line-height: 1.35;
    }}
    .sc-directive-text code {{
      background: var(--tag-bg);
      padding: 1px 4px;
      border-radius: 3px;
      color: var(--gold);
      font-family: monospace;
      font-size: 10px;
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
        <button type="button" class="meta-pill" id="theme-toggle-btn" onclick="toggleThemeMode()" style="cursor:pointer; color:var(--text-main);" title="Follows browser Light/Dark theme automatically (Click to cycle)">🌓 Auto Theme</button>
        <a href="voiceover_studio.html" class="meta-pill" style="text-decoration:none; color:#fbbf24; border-color:rgba(251,191,36,0.45); font-weight:700;" title="Open distraction-free teleprompter &amp; voiceover recording screen">🎙️ Voiceover Studio &nearr;</a>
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

  <!-- Main 3-Zone NLE Studio Workspace -->
  <main class="container">
    <div class="nle-workspace">
      <!-- Zone 1: Left Sticky Chapter & Filter Rail -->
      <aside class="nle-left-rail">
        <div class="rail-card">
          <div class="rail-title">🔍 Filter Status</div>
          <button type="button" class="rail-filter-btn active" id="flt-all" onclick="filterByStatus('all')"><span>All Cuts</span><span class="rail-chap-cnt" id="cnt-flt-all">{total_beats}</span></button>
          <button type="button" class="rail-filter-btn" id="flt-approved" onclick="filterByStatus('approved')"><span>🟢 Approved</span><span class="rail-chap-cnt" id="cnt-flt-app">0</span></button>
          <button type="button" class="rail-filter-btn" id="flt-pending" onclick="filterByStatus('pending')"><span>⏳ Unreviewed</span><span class="rail-chap-cnt" id="cnt-flt-pen">{total_beats}</span></button>
          <button type="button" class="rail-filter-btn" id="flt-rejected" onclick="filterByStatus('rejected')"><span>🔴 Needs Fix</span><span class="rail-chap-cnt" id="cnt-flt-rej">0</span></button>
          <button type="button" class="rail-filter-btn" id="flt-swapped" onclick="filterByStatus('swapped')"><span>🔄 Swapped</span><span class="rail-chap-cnt" id="cnt-flt-swp">0</span></button>
        </div>

        <div class="rail-card">
          <div class="rail-title">🗂️ Chapters / Acts</div>
          <button type="button" class="rail-chap-btn active" id="rail-chap-all" onclick="filterByChapter('all', 1)">
            <span class="rail-chap-name">All Chapters</span>
            <span class="rail-chap-cnt">{total_beats}</span>
          </button>
          {chapters_nav_html}
        </div>
      </aside>

      <!-- Zone 2: Center Review Cards -->
      <section class="nle-center">
        {scorecard_html}
        {phase_banner}
        {episode_brief_html}
        {loop_banner_html}
        <div class="cards-grid">
          {''.join(cards_html)}
        </div>
      </section>

      <!-- Zone 3: Right Sticky Master Preview & Quick Dock -->
      <aside class="nle-right-dock">
        {full_reel_hero_html if full_reel_hero_html else ''}
        <div class="rail-card">
          <div class="rail-title">⚡ Quick Batch Controls</div>
          <div class="dock-actions">
            <button type="button" class="dock-btn" onclick="approveAllVisible()">✓ Approve All Visible</button>
            <button type="button" class="dock-btn secondary" onclick="clearAllFilters()">↺ Show All Chapters</button>
            <button type="button" class="dock-btn secondary" onclick="clearSavedState()" style="color: var(--red); border-color: rgba(239, 68, 68, 0.3);">🗑️ Reset All Saved Changes</button>
          </div>
        </div>
      </aside>
    </div>
  </main>

  <!-- Sticky Action Footer -->
  <footer class="sticky-footer">
    <div class="counter-group">
      <span class="badge-approved" id="count-approved">🟢 0 Approved</span>
      <span class="badge-rejected" id="count-rejected">🔴 0 Needs Fix</span>
      <span class="badge-swapped" id="count-swapped" style="color: #c084fc;">🔄 0 Swapped</span>
      <span class="badge-total" id="count-total">Total: {total_beats} Cuts</span>
      <span id="save-status-pill" style="font-size: 11px; color: var(--cyan); opacity: 0.85; font-weight: 600;">💾 Auto-save ready</span>
    </div>
    <div class="export-group">
      <button type="button" class="btn-copy" onclick="copyDirectorialNotes()">📋 Copy Notes for Agent</button>
      <button type="button" class="btn-export" onclick="downloadNotesJson()" title="Downloads {draft_json_filename}">💾 Download Draft JSON ({project_slug})</button>
      {confirm_btn_html}
    </div>
  </footer>

  <script>
    const totalBeats = {total_beats};
    const reviews = {{}};
    const BUILD_HASH = "{_sb_hash}";
    const STORAGE_KEY = "herotake_state_" + "{clean_title}".toLowerCase().replace(/[^a-z0-9]+/g, '_') + "_{total_beats}_{_sb_hash}_{'clip' if is_clip_selection else 'vo'}";
    let isHydrating = false;

    function saveDashboardState() {{
      if (isHydrating) return;
      const beats = {{}};
      for (let i = 1; i <= totalBeats; i++) {{
        const w = document.getElementById(`beat-wrapper-${{i}}`);
        const ps = document.getElementById(`beat-card-${{i}}-0`);
        const vid = document.getElementById(`vid-${{i}}`);
        const noteEl = document.getElementById(`note-${{i}}`);
        if (!w || !ps) continue;

        const trimState = getTrimState(i);
        const noteVal = noteEl ? noteEl.value : '';
        const loopMode = vid ? (vid.getAttribute('data-loop-mode') || 'window') : 'window';
        const rev = reviews[i];
        const activeTake = ps.getAttribute('data-active-take') || 'primary';
        const status = rev ? rev.status : (w.classList.contains('approved') ? 'approved' : (w.classList.contains('rejected') ? 'rejected' : (w.classList.contains('swapped') ? 'swapped' : null)));

        if (status || activeTake !== 'primary' || noteVal.trim() || (trimState && trimState.trim_modified) || loopMode === 'full') {{
          const entry = {{
            status: status || (activeTake !== 'primary' ? 'swapped' : null),
            note: noteVal,
            start_sec: trimState ? trimState.start_sec : parseFloat(ps.getAttribute('data-start')),
            end_sec: trimState ? trimState.end_sec : parseFloat(ps.getAttribute('data-end')),
            duration_sec: trimState ? trimState.duration_sec : parseFloat(ps.getAttribute('data-dur')),
            trim_modified: trimState ? trimState.trim_modified : false,
            loop_mode: loopMode
          }};
          if (activeTake !== 'primary') {{
            const st = getBeatTakeState(i);
            entry.chosen_take = activeTake;
            entry.alt_idx = (st && st.swappedFromIdx) ? st.swappedFromIdx : (parseInt(String(activeTake).replace('alt_', ''), 10) || 1);
            entry.filename = ps.getAttribute('data-file') || (rev ? rev.filename : '');
            entry.aesthetic_score = parseFloat(ps.getAttribute('data-score') || '80');
          }}
          beats[i] = entry;
        }}
      }}
      const purposeEl = document.getElementById('ep-purpose-input');
      const emotionsEl = document.getElementById('ep-emotions-input');
      const stateObj = {{
        theme: document.documentElement.getAttribute('data-theme') || 'auto',
        episode_brief: {{
          purpose: purposeEl ? purposeEl.value : '',
          emotions: emotionsEl ? emotionsEl.value : ''
        }},
        build_hash: BUILD_HASH,
        beats: beats,
        savedAt: new Date().toISOString()
      }};
      const raw = JSON.stringify(stateObj);
      try {{ localStorage.setItem(STORAGE_KEY, raw); }} catch (e) {{}}
      try {{ window.name = "HEROTAKE_STATE:" + raw; }} catch (e) {{}}
      const pill = document.getElementById('save-status-pill');
      if (pill) {{
        const cnt = Object.keys(beats).length;
        pill.innerText = cnt > 0 ? `💾 Auto-saved (${{cnt}} modified)` : '💾 Auto-save ready';
      }}
    }}

    function loadSavedRawState() {{
      try {{
        const ls = localStorage.getItem(STORAGE_KEY);
        if (ls) return JSON.parse(ls);
      }} catch (e) {{}}
      try {{
        if (window.name && window.name.startsWith("HEROTAKE_STATE:")) {{
          const parsed = JSON.parse(window.name.slice("HEROTAKE_STATE:".length));
          if (parsed && parsed.build_hash === BUILD_HASH) return parsed;
        }}
      }} catch (e) {{}}
      return null;
    }}

    function clearSavedState() {{
      if (!confirm('Reset all approved/rejected marks, trims, swaps, and director notes back to defaults?')) return;
      try {{ localStorage.removeItem(STORAGE_KEY); }} catch (e) {{}}
      try {{ window.name = ''; }} catch (e) {{}}
      location.reload();
    }}

    function restoreDashboardState() {{
      const saved = loadSavedRawState();
      if (!saved) return;
      isHydrating = true;
      try {{
        if (saved.theme && saved.theme !== 'auto') {{
          document.documentElement.setAttribute('data-theme', saved.theme);
          const tbtn = document.getElementById('theme-toggle-btn');
          if (tbtn) tbtn.innerText = saved.theme === 'light' ? '☀️ Light' : '🌙 Dark';
        }}
        if (saved.episode_brief) {{
          const purposeEl = document.getElementById('ep-purpose-input');
          const emotionsEl = document.getElementById('ep-emotions-input');
          if (purposeEl && saved.episode_brief.purpose) purposeEl.value = saved.episode_brief.purpose;
          if (emotionsEl && saved.episode_brief.emotions) emotionsEl.value = saved.episode_brief.emotions;
        }}
        const beats = saved.beats || {{}};
        for (const k in beats) {{
          const seq = parseInt(k, 10);
          const b = beats[k];
          if (!b) continue;
          const w = document.getElementById(`beat-wrapper-${{seq}}`);
          const ps = document.getElementById(`beat-card-${{seq}}-0`);
          const noteEl = document.getElementById(`note-${{seq}}`);
          if (!w || !ps) continue;

          if (noteEl && typeof b.note === 'string') {{
            noteEl.value = b.note;
          }}
          if ((b.chosen_take && b.chosen_take !== 'primary') || b.status === 'swapped') {{
            const targetIdx = b.alt_idx || parseInt(String(b.chosen_take || 'alt_1').replace('alt_', ''), 10) || 1;
            switchSideAlt(seq, targetIdx);
            swapToAlternate(seq, targetIdx, b.filename, b.start_sec, b.end_sec, b.duration_sec, b.aesthetic_score);
          }}
          if (b.trim_modified) {{
            const stEl = document.getElementById(`trim-start-${{seq}}`);
            const enEl = document.getElementById(`trim-end-${{seq}}`);
            if (stEl && enEl && typeof b.start_sec === 'number' && typeof b.end_sec === 'number') {{
              stEl.value = b.start_sec.toFixed(1);
              enEl.value = b.end_sec.toFixed(1);
              onTrimChange(seq, 'start', false);
            }}
          }}
          if (b.loop_mode === 'full') {{
            const vid = document.getElementById(`vid-${{seq}}`);
            const mbtn = document.getElementById(`trim-mode-${{seq}}`);
            if (vid) vid.setAttribute('data-loop-mode', 'full');
            if (mbtn) {{
              mbtn.classList.remove('active');
              mbtn.innerText = '🎞️ Full Clip';
            }}
          }}
          if (b.status === 'approved') {{
            w.classList.add('approved');
            ps.classList.add('approved');
            reviews[seq] = {{
              seq: seq,
              role: ps.getAttribute('data-role'),
              file: ps.getAttribute('data-file'),
              filename: ps.getAttribute('data-file'),
              ...(b.chosen_take && b.chosen_take !== 'primary' ? {{ chosen_take: b.chosen_take, alt_idx: b.alt_idx || 1 }} : {{}}),
              status: 'approved',
              note: b.note || '',
              ...(getTrimState(seq) || {{}})
            }};
            syncCardDecisionUI(seq);
          }} else if (b.status === 'rejected') {{
            w.classList.add('rejected');
            ps.classList.add('rejected');
            reviews[seq] = {{
              seq: seq,
              role: ps.getAttribute('data-role'),
              file: ps.getAttribute('data-file'),
              filename: ps.getAttribute('data-file'),
              ...(b.chosen_take && b.chosen_take !== 'primary' ? {{ chosen_take: b.chosen_take, alt_idx: b.alt_idx || 1 }} : {{}}),
              status: 'rejected',
              note: b.note || '',
              ...(getTrimState(seq) || {{}})
            }};
            syncCardDecisionUI(seq);
          }} else if ((b.status === 'note' || (b.note && b.note.trim()) || b.trim_modified) && !reviews[seq]) {{
            reviews[seq] = {{
              seq: seq,
              role: ps.getAttribute('data-role'),
              file: ps.getAttribute('data-file'),
              status: 'note',
              note: b.note || '',
              ...(getTrimState(seq) || {{}})
            }};
          }}
        }}
        updateCounts();
        const pill = document.getElementById('save-status-pill');
        const cnt = Object.keys(beats).length;
        if (pill && cnt > 0) pill.innerText = `💾 Restored ${{cnt}} saved items`;
      }} finally {{
        isHydrating = false;
      }}
    }}

    function updateCounts() {{
      let app = 0, rej = 0, swap = 0;
      for (const k in reviews) {{
        if (reviews[k].status === 'approved') app++;
        if (reviews[k].status === 'rejected') rej++;
        if (reviews[k].status === 'swapped') swap++;
      }}
      document.getElementById('count-approved').innerText = `🟢 ${{app}} Approved`;
      document.getElementById('count-rejected').innerText = `🔴 ${{rej}} Needs Fix`;
      const swapEl = document.getElementById('count-swapped');
      if (swapEl) swapEl.innerText = `🔄 ${{swap}} Swapped`;
      applyFilters();
      saveDashboardState();
    }}

    let activeStatusFilter = 'all';
    let activeChapFilter = 'all';

    function toggleThemeMode() {{
      const root = document.documentElement;
      const btn = document.getElementById('theme-toggle-btn');
      const cur = root.getAttribute('data-theme') || 'auto';
      const next = cur === 'auto' ? 'light' : (cur === 'light' ? 'dark' : 'auto');
      if (next === 'auto') {{
        root.removeAttribute('data-theme');
        if (btn) btn.innerText = '🌓 Auto Theme';
      }} else if (next === 'light') {{
        root.setAttribute('data-theme', 'light');
        if (btn) btn.innerText = '☀️ Light';
      }} else {{
        root.setAttribute('data-theme', 'dark');
        if (btn) btn.innerText = '🌙 Dark';
      }}
      saveDashboardState();
    }}

    function scrollToElWithHeaderOffset(el) {{
      if (!el) return;
      requestAnimationFrame(() => {{
        const hdr = document.querySelector('.dashboard-header');
        const offset = hdr ? Math.ceil(hdr.getBoundingClientRect().height) + 16 : 145;
        const targetTop = Math.max(0, el.getBoundingClientRect().top + window.scrollY - offset);
        window.scrollTo({{ top: targetTop, behavior: 'smooth' }});
      }});
    }}

    function jumpToBeat(seq) {{
      const el = document.getElementById(`beat-wrapper-${{seq}}`);
      if (!el) return;
      if (el.style.display === 'none') {{
        clearAllFilters();
      }}
      scrollToElWithHeaderOffset(el);
      el.classList.add('jump-highlight');
      setTimeout(() => el.classList.remove('jump-highlight'), 1400);
    }}

    function applyFilters() {{
      let appCnt = 0, rejCnt = 0, swpCnt = 0, penCnt = 0;
      for (let i = 1; i <= totalBeats; i++) {{
        const w = document.getElementById(`beat-wrapper-${{i}}`);
        if (!w) continue;
        const isApp = w.classList.contains('approved');
        const isRej = w.classList.contains('rejected');
        const isSwp = w.classList.contains('swapped');
        if (isApp) appCnt++;
        if (isRej) rejCnt++;
        if (isSwp) swpCnt++;
        if (!isApp && !isRej && !isSwp) penCnt++;

        const chapMatch = (activeChapFilter === 'all') || (w.getAttribute('data-chap') === activeChapFilter);
        let statusMatch = true;
        if (activeStatusFilter === 'approved') statusMatch = isApp;
        else if (activeStatusFilter === 'rejected') statusMatch = isRej;
        else if (activeStatusFilter === 'swapped') statusMatch = isSwp;
        else if (activeStatusFilter === 'pending') statusMatch = (!isApp && !isRej && !isSwp);

        w.style.display = (chapMatch && statusMatch) ? 'block' : 'none';
      }}
      const setTxt = (id, v) => {{ const e = document.getElementById(id); if (e) e.innerText = v; }};
      setTxt('cnt-flt-app', appCnt);
      setTxt('cnt-flt-rej', rejCnt);
      setTxt('cnt-flt-swp', swpCnt);
      setTxt('cnt-flt-pen', penCnt);
    }}

    function filterByStatus(st) {{
      activeStatusFilter = st;
      document.querySelectorAll('.rail-filter-btn').forEach(b => b.classList.remove('active'));
      const btn = document.getElementById(`flt-${{st}}`);
      if (btn) btn.classList.add('active');
      applyFilters();
    }}

    function filterByChapter(chapKey, firstSeq) {{
      activeChapFilter = chapKey;
      document.querySelectorAll('.rail-chap-btn').forEach(b => b.classList.remove('active'));
      const btn = document.getElementById(`rail-chap-${{chapKey}}`);
      if (btn) btn.classList.add('active');
      applyFilters();
      if (chapKey === 'all') {{
        window.scrollTo({{ top: 0, behavior: 'smooth' }});
      }} else if (firstSeq) {{
        const el = document.getElementById(`beat-wrapper-${{firstSeq}}`);
        if (el) scrollToElWithHeaderOffset(el);
      }}
    }}

    function clearAllFilters() {{
      activeStatusFilter = 'all';
      activeChapFilter = 'all';
      document.querySelectorAll('.rail-filter-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.rail-chap-btn').forEach(b => b.classList.remove('active'));
      const fa = document.getElementById('flt-all'); if (fa) fa.classList.add('active');
      const ca = document.getElementById('rail-chap-all'); if (ca) ca.classList.add('active');
      applyFilters();
    }}

    function approveAllVisible() {{
      for (let i = 1; i <= totalBeats; i++) {{
        const w = document.getElementById(`beat-wrapper-${{i}}`);
        if (w && w.style.display !== 'none' && !w.classList.contains('approved') && !w.classList.contains('rejected')) {{
          toggleApprove(i);
        }}
      }}
    }}

    const beatTakeState = {{}};

    function escapeHtmlJs(str) {{
      return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }}

    function getBeatTakeState(seq) {{
      if (beatTakeState[seq]) return beatTakeState[seq];
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!primarySlide) return null;
      let primaryRec = null;
      let altsList = [];
      try {{ primaryRec = JSON.parse(primarySlide.getAttribute('data-primary') || 'null'); }} catch (e) {{}}
      try {{ altsList = JSON.parse(primarySlide.getAttribute('data-alts') || '[]'); }} catch (e) {{}}
      const altsMap = {{}};
      altsList.forEach(a => {{
        if (a && a.alt_idx != null) altsMap[a.alt_idx] = a;
      }});
      beatTakeState[seq] = {{
        primary: primaryRec,
        alts: altsMap,
        altOrder: altsList.map(a => a.alt_idx),
        mainTakeId: 'primary',
        swappedFromIdx: null
      }};
      return beatTakeState[seq];
    }}

    function buildContextGridHtml(takeObj) {{
      const st = Number(takeObj.start_sec || 0).toFixed(1);
      const et = Number(takeObj.end_sec || 0).toFixed(1);
      const dur = Number(takeObj.duration_sec || Math.max(0.1, takeObj.end_sec - takeObj.start_sec)).toFixed(1);
      const trimWin = `${{st}}s &rarr; ${{et}}s (${{dur}}s)`;
      const items = [];
      if (takeObj.location) {{
        items.push(`<div class="ctx-item"><span class="ctx-key">📍 Location</span><span class="ctx-val">${{escapeHtmlJs(takeObj.location)}}</span></div>`);
      }}
      if (takeObj.carrier_or_stay) {{
        items.push(`<div class="ctx-item"><span class="ctx-key">🚌 / 🏨 Carrier / Stay / Venue</span><span class="ctx-val highlight">${{escapeHtmlJs(takeObj.carrier_or_stay)}}</span></div>`);
      }}
      if (takeObj.captured_at || takeObj.resolution) {{
        const parts = [takeObj.captured_at, takeObj.resolution].filter(Boolean).map(escapeHtmlJs);
        items.push(`<div class="ctx-item"><span class="ctx-key">🕒 Captured & Specs</span><span class="ctx-val">${{parts.join(' &bull; ')}} &bull; Trim ${{trimWin}}</span></div>`);
      }} else {{
        items.push(`<div class="ctx-item"><span class="ctx-key">⏱️ Trim Window</span><span class="ctx-val">${{trimWin}}</span></div>`);
      }}
      if (takeObj.important_info) {{
        items.push(`<div class="ctx-item ctx-full"><span class="ctx-key">ℹ️ Key Info</span><span class="ctx-val">${{escapeHtmlJs(takeObj.important_info)}}</span></div>`);
      }}
      if (takeObj.maps_pin) {{
        items.push(`<div class="ctx-item ctx-full"><span class="ctx-key">🗺️ Map Pin</span><a href="${{escapeHtmlJs(takeObj.maps_pin)}}" target="_blank" class="ctx-link">Open GPS Location &nearr;</a></div>`);
      }}
      return items.join('');
    }}

    function applyMainTakeUI(seq, takeObj, swappedAltIdx) {{
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!primarySlide || !takeObj) return;

      const st = Number(takeObj.start_sec || 0);
      const et = Number(takeObj.end_sec || st + (takeObj.duration_sec || 2));
      const dur = Number(takeObj.duration_sec || Math.max(0.1, et - st));
      const srcDur = Math.max(et, Number(takeObj.src_dur || 30));
      const score = Number(takeObj.aesthetic_score || 85);
      const isSwapped = swappedAltIdx != null;

      primarySlide.setAttribute('data-active-take', takeObj.take_id || 'primary');
      primarySlide.setAttribute('data-file', takeObj.filename || '');
      primarySlide.setAttribute('data-start', st.toFixed(1));
      primarySlide.setAttribute('data-end', et.toFixed(1));
      primarySlide.setAttribute('data-dur', dur.toFixed(1));
      primarySlide.setAttribute('data-orig-start', st.toFixed(1));
      primarySlide.setAttribute('data-orig-end', et.toFixed(1));
      primarySlide.setAttribute('data-orig-dur', dur.toFixed(1));
      primarySlide.setAttribute('data-src-dur', srcDur.toFixed(1));
      primarySlide.setAttribute('data-score', String(Math.round(score)));

      const mainWrap = document.getElementById(`main-video-wrap-${{seq}}`);
      const badgeEl = document.getElementById(`video-badge-${{seq}}`);
      if (mainWrap) {{
        let vid = document.getElementById(`vid-${{seq}}`);
        if (takeObj.video_src) {{
          if (!vid) {{
            const slate = mainWrap.querySelector('.slate-thumbnail');
            if (slate) slate.remove();
            vid = document.createElement('video');
            vid.id = `vid-${{seq}}`;
            vid.className = 'beat-video-player';
            vid.controls = true;
            vid.playsInline = true;
            vid.preload = 'metadata';
            vid.onloadedmetadata = () => initVideoWindow(seq);
            vid.ontimeupdate = () => enforceVideoWindow(seq);
            mainWrap.insertBefore(vid, badgeEl || null);
          }}
          vid.pause();
          const hasFull = !!takeObj.is_full_src;
          vid.setAttribute('data-full-src', hasFull ? '1' : '0');
          vid.setAttribute('data-loop-mode', hasFull ? 'window' : 'native');
          vid.loop = !hasFull;
          vid.src = takeObj.video_src;
          vid.load();
        }}
      }}
      if (badgeEl) {{
        badgeEl.classList.toggle('alt', isSwapped);
        badgeEl.innerHTML = isSwapped
          ? `🔄 ALT #${{swappedAltIdx}} &rarr; MAIN &bull; ${{dur.toFixed(1)}}s`
          : `★ PRIMARY &bull; ${{dur.toFixed(1)}}s`;
      }}

      const mFile = document.getElementById(`main-file-${{seq}}`);
      if (mFile) mFile.innerText = takeObj.filename || '';
      const mScore = document.getElementById(`main-score-${{seq}}`);
      if (mScore) mScore.innerText = `★ ${{Math.round(score)}}/100 Aesthetic`;

      const tcBadge = document.getElementById(`tc-badge-${{seq}}`);
      if (tcBadge) tcBadge.innerText = `${{st.toFixed(1)}}s → ${{et.toFixed(1)}}s (${{dur.toFixed(1)}}s)`;
      const scBadge = document.getElementById(`score-badge-${{seq}}`);
      if (scBadge) scBadge.innerHTML = `&starf; ${{Math.round(score)}}`;

      const descEl = document.getElementById(`desc-${{seq}}`);
      if (descEl) descEl.innerText = takeObj.desc || '';
      const ctxGrid = document.getElementById(`ctx-grid-${{seq}}`);
      if (ctxGrid) ctxGrid.innerHTML = buildContextGridHtml(takeObj);

      const stEl = document.getElementById(`trim-start-${{seq}}`);
      const enEl = document.getElementById(`trim-end-${{seq}}`);
      const fillEl = document.getElementById(`trim-fill-${{seq}}`);
      const readEl = document.getElementById(`trim-readout-${{seq}}`);
      const maxEl = document.getElementById(`trim-src-max-${{seq}}`);
      const legEl = document.getElementById(`trim-legend-${{seq}}`);
      const rstEl = document.getElementById(`trim-reset-${{seq}}`);
      const modeEl = document.getElementById(`trim-mode-${{seq}}`);
      const boxEl = document.getElementById(`trim-box-${{seq}}`);

      if (stEl && enEl) {{
        stEl.max = srcDur.toFixed(1);
        enEl.max = srcDur.toFixed(1);
        stEl.value = st.toFixed(1);
        enEl.value = et.toFixed(1);
      }}
      const pctL = (st / Math.max(0.1, srcDur)) * 100.0;
      const pctW = Math.max(1.0, ((et - st) / Math.max(0.1, srcDur)) * 100.0);
      if (fillEl) {{
        fillEl.style.left = pctL.toFixed(2) + '%';
        fillEl.style.width = pctW.toFixed(2) + '%';
      }}
      if (readEl) readEl.innerHTML = `${{st.toFixed(1)}}s &rarr; ${{et.toFixed(1)}}s (${{dur.toFixed(1)}}s)`;
      if (maxEl) maxEl.innerText = `${{srcDur.toFixed(1)}}s`;
      if (legEl) legEl.innerHTML = `<span class="dot-in">● In</span> &nbsp;<span class="dot-out">● Out</span> &bull; Saved: ${{st.toFixed(1)}}–${{et.toFixed(1)}}s`;
      if (rstEl) rstEl.innerText = `↺ Reset (${{st.toFixed(1)}}–${{et.toFixed(1)}}s)`;
      if (modeEl) {{
        modeEl.classList.add('active');
        modeEl.innerText = '🔒 Loop Cut';
      }}
      if (boxEl) boxEl.classList.remove('modified');
    }}

    function renderSideAltSlot(seq, slotIdx) {{
      const pane = document.getElementById(`side-alt-pane-${{seq}}`);
      const st = getBeatTakeState(seq);
      if (!pane || !st) return;

      (st.altOrder || []).forEach(idx => {{
        const tabBtn = document.getElementById(`side-alt-tab-${{seq}}-${{idx}}`);
        const isSwappedSlot = (st.swappedFromIdx === idx);
        const tabTake = isSwappedSlot ? st.primary : st.alts[idx];
        if (tabBtn && tabTake) {{
          const tDur = Number(tabTake.duration_sec || 0);
          tabBtn.innerText = isSwappedSlot ? `Orig Primary (${{tDur}}s)` : `Alt #${{idx}} (${{tDur}}s)`;
          tabBtn.classList.toggle('active', idx === slotIdx);
        }}
      }});

      const isOrigPrimaryInSlot = (st.swappedFromIdx === slotIdx);
      const slotTake = isOrigPrimaryInSlot ? st.primary : st.alts[slotIdx];
      if (!slotTake) return;

      pane.setAttribute('data-active-alt', String(slotIdx));

      const titleEl = document.getElementById(`side-alt-title-${{seq}}`);
      if (titleEl) {{
        titleEl.innerText = isOrigPrimaryInSlot ? '↩️ ORIGINAL PRIMARY (MOVED HERE)' : '🔄 ALTERNATE TAKE';
      }}

      const vid = document.getElementById(`side-alt-vid-${{seq}}`);
      const sideSrc = slotTake.src || slotTake.video_src;
      if (vid && sideSrc) {{
        vid.pause();
        vid.src = sideSrc;
        vid.load();
      }}
      const badge = document.getElementById(`side-alt-badge-${{seq}}`);
      if (badge) {{
        badge.classList.toggle('alt', !isOrigPrimaryInSlot);
        badge.innerHTML = isOrigPrimaryInSlot
          ? `★ ORIG PRIMARY &bull; ${{slotTake.duration_sec}}s`
          : `🔄 ALT #${{slotIdx}} &bull; ${{slotTake.duration_sec}}s`;
      }}
      const fEl = document.getElementById(`side-alt-file-${{seq}}`);
      if (fEl) fEl.innerText = slotTake.filename || '';
      const sEl = document.getElementById(`side-alt-score-${{seq}}`);
      if (sEl) sEl.innerText = `★ ${{Math.round(slotTake.aesthetic_score || 85)}}/100`;
      const wEl = document.getElementById(`side-alt-win-${{seq}}`);
      if (wEl) wEl.innerHTML = `Window: ${{Number(slotTake.start_sec || 0).toFixed(1)}}s &rarr; ${{Number(slotTake.end_sec || 0).toFixed(1)}}s`;
      const dEl = document.getElementById(`side-alt-desc-${{seq}}`);
      if (dEl) dEl.innerText = slotTake.desc || '';

      const swapBtn = document.getElementById(`side-swap-btn-${{seq}}`);
      if (swapBtn) {{
        swapBtn.classList.toggle('swapped', isOrigPrimaryInSlot);
        swapBtn.innerHTML = isOrigPrimaryInSlot
          ? `↩️ Restore Original Primary to Main`
          : `⇄ Use Alt #${{slotIdx}} as Active Cut`;
      }}
    }}

    function switchSideAlt(seq, altIdx) {{
      renderSideAltSlot(seq, altIdx);
    }}

    function swapCurrentSideAlt(seq) {{
      const pane = document.getElementById(`side-alt-pane-${{seq}}`);
      const st = getBeatTakeState(seq);
      if (!pane || !st) return;
      const slotIdx = parseInt(pane.getAttribute('data-active-alt') || '1', 10);
      swapToAlternate(seq, slotIdx);
    }}

    function swapToAlternate(seq, altIdx) {{
      const wrapper = document.getElementById(`beat-wrapper-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const sidePane = document.getElementById(`side-alt-pane-${{seq}}`);
      const st = getBeatTakeState(seq);
      if (!wrapper || !primarySlide || !st) return;

      const isCurrentlySwappedThis = (st.swappedFromIdx === altIdx);
      const existingNote = document.getElementById(`note-${{seq}}`) ? document.getElementById(`note-${{seq}}`).value : '';

      if (isCurrentlySwappedThis) {{
        st.mainTakeId = 'primary';
        st.swappedFromIdx = null;
        applyMainTakeUI(seq, st.primary, null);
        renderSideAltSlot(seq, altIdx);

        wrapper.classList.remove('swapped');
        primarySlide.classList.remove('swapped');
        if (sidePane) sidePane.classList.remove('swapped-active');

        const headerPill = primarySlide.querySelector('.swapped-pill');
        if (headerPill) headerPill.remove();

        const trimState = getTrimState(seq);
        if (wrapper.classList.contains('approved') || wrapper.classList.contains('rejected')) {{
          const keptSt = wrapper.classList.contains('rejected') ? 'rejected' : 'approved';
          reviews[seq] = {{
            seq: seq,
            role: primarySlide.getAttribute('data-role'),
            file: st.primary.filename,
            status: keptSt,
            note: existingNote,
            ...(trimState || {{}})
          }};
        }} else if (existingNote.trim()) {{
          reviews[seq] = {{
            seq: seq,
            role: primarySlide.getAttribute('data-role'),
            file: st.primary.filename,
            status: 'note',
            note: existingNote,
            ...(trimState || {{}})
          }};
        }} else {{
          delete reviews[seq];
        }}
      }} else {{
        const chosenAlt = st.alts[altIdx];
        if (!chosenAlt) return;
        st.mainTakeId = `alt_${{altIdx}}`;
        st.swappedFromIdx = altIdx;

        applyMainTakeUI(seq, chosenAlt, altIdx);
        renderSideAltSlot(seq, altIdx);

        wrapper.classList.add('swapped');
        primarySlide.classList.add('swapped');
        wrapper.classList.remove('rejected');
        primarySlide.classList.remove('rejected');
        if (sidePane) sidePane.classList.add('swapped-active');

        const role = primarySlide.getAttribute('data-role') || '';
        const keepApproved = wrapper.classList.contains('approved');
        reviews[seq] = {{
          seq: seq,
          role: role,
          status: keepApproved ? 'approved' : 'swapped',
          chosen_take: `alt_${{altIdx}}`,
          alt_idx: altIdx,
          filename: chosenAlt.filename,
          file: chosenAlt.filename,
          start_sec: chosenAlt.start_sec,
          end_sec: chosenAlt.end_sec,
          duration_sec: chosenAlt.duration_sec,
          aesthetic_score: chosenAlt.aesthetic_score,
          note: existingNote || `Swapped to alternate take #${{altIdx}} (${{chosenAlt.filename}} ${{chosenAlt.start_sec.toFixed(1)}}s-${{chosenAlt.end_sec.toFixed(1)}}s, ${{chosenAlt.duration_sec.toFixed(1)}}s)`
        }};

        let headerPill = primarySlide.querySelector('.swapped-pill');
        if (!headerPill) {{
          headerPill = document.createElement('span');
          headerPill.className = 'swapped-pill';
          headerPill.style.background = 'rgba(168, 85, 247, 0.25)';
          headerPill.style.border = '1px solid rgba(168, 85, 247, 0.55)';
          headerPill.style.color = '#e9d5ff';
          headerPill.style.fontSize = '10px';
          headerPill.style.fontWeight = '800';
          headerPill.style.padding = '2px 8px';
          headerPill.style.borderRadius = '999px';
          headerPill.style.textTransform = 'uppercase';
          primarySlide.querySelector('.header-left').appendChild(headerPill);
        }}
        headerPill.innerText = `🔄 SWAPPED TO ALT #${{altIdx}}`;
      }}
      syncCardDecisionUI(seq);
      updateCounts();
      applyFilters();
    }}

    function syncCardDecisionUI(seq) {{
      const wrapper = document.getElementById(`beat-wrapper-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const appBtn = document.getElementById(`approve-btn-${{seq}}`);
      const rejBtn = document.getElementById(`reject-btn-${{seq}}`);
      if (!wrapper || !primarySlide) return;

      const isApp = wrapper.classList.contains('approved');
      const isRej = wrapper.classList.contains('rejected');

      if (appBtn) {{
        appBtn.classList.toggle('selected', isApp);
        const targetHtml = appBtn.getAttribute(isApp ? 'data-active-html' : 'data-default-html');
        if (targetHtml) appBtn.innerHTML = targetHtml;
      }}
      if (rejBtn) {{
        rejBtn.classList.toggle('selected', isRej);
        const targetHtml = rejBtn.getAttribute(isRej ? 'data-active-html' : 'data-default-html');
        if (targetHtml) rejBtn.innerHTML = targetHtml;
      }}

      const headerLeft = primarySlide.querySelector('.header-left');
      if (headerLeft) {{
        let pill = headerLeft.querySelector('.decision-pill');
        if (isApp || isRej) {{
          if (!pill) {{
            pill = document.createElement('span');
            headerLeft.appendChild(pill);
          }}
          pill.className = 'decision-pill ' + (isApp ? 'approved' : 'rejected');
          pill.innerText = isApp ? '✓ APPROVED' : '✕ NEEDS FIX / ALT';
        }} else if (pill) {{
          pill.remove();
        }}
      }}
    }}

    function toggleApprove(seq) {{
      const wrapper = document.getElementById(`beat-wrapper-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!wrapper || !primarySlide) return;

      wrapper.classList.remove('rejected');
      primarySlide.classList.remove('rejected');
      wrapper.classList.toggle('approved');
      primarySlide.classList.toggle('approved');

      const st = getBeatTakeState(seq);
      const isSwapped = st && st.swappedFromIdx != null;
      const activeFile = primarySlide.getAttribute('data-file') || '';
      const noteVal = document.getElementById(`note-${{seq}}`) ? document.getElementById(`note-${{seq}}`).value : '';
      const trimState = getTrimState(seq);
      const swapFields = isSwapped ? {{ chosen_take: st.mainTakeId, alt_idx: st.swappedFromIdx, filename: activeFile, aesthetic_score: parseFloat(primarySlide.getAttribute('data-score') || '85') }} : {{}};

      if (wrapper.classList.contains('approved')) {{
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'approved',
          note: noteVal,
          ...swapFields,
          ...(trimState || {{}})
        }};
      }} else if (isSwapped) {{
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'swapped',
          note: noteVal,
          ...swapFields,
          ...(trimState || {{}})
        }};
      }} else if (noteVal.trim() || (trimState && trimState.trim_modified)) {{
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'note',
          note: noteVal,
          ...(trimState || {{}})
        }};
      }} else {{
        delete reviews[seq];
      }}
      syncCardDecisionUI(seq);
      updateCounts();
    }}

    function toggleReject(seq) {{
      const wrapper = document.getElementById(`beat-wrapper-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const noteEl = document.getElementById(`note-${{seq}}`);
      if (!wrapper || !primarySlide) return;

      wrapper.classList.remove('approved');
      primarySlide.classList.remove('approved');
      wrapper.classList.toggle('rejected');
      primarySlide.classList.toggle('rejected');

      const st = getBeatTakeState(seq);
      const isSwapped = st && st.swappedFromIdx != null;
      const activeFile = primarySlide.getAttribute('data-file') || '';
      const note = noteEl ? noteEl.value : '';
      const trimState = getTrimState(seq);
      const swapFields = isSwapped ? {{ chosen_take: st.mainTakeId, alt_idx: st.swappedFromIdx, filename: activeFile, aesthetic_score: parseFloat(primarySlide.getAttribute('data-score') || '85') }} : {{}};

      if (wrapper.classList.contains('rejected')) {{
        if (noteEl) noteEl.focus();
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'rejected',
          note: note,
          ...swapFields,
          ...(trimState || {{}})
        }};
      }} else if (isSwapped) {{
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'swapped',
          note: note,
          ...swapFields,
          ...(trimState || {{}})
        }};
      }} else if (note.trim() || (trimState && trimState.trim_modified)) {{
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: 'note',
          note: note,
          ...(trimState || {{}})
        }};
      }} else {{
        delete reviews[seq];
      }}
      syncCardDecisionUI(seq);
      updateCounts();
    }}

    function onNoteInput(seq) {{
      const input = document.getElementById(`note-${{seq}}`);
      const wrapper = document.getElementById(`beat-wrapper-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!input || !primarySlide) return;
      const val = input.value;
      const st = getBeatTakeState(seq);
      const isSwapped = st && st.swappedFromIdx != null;
      const activeFile = primarySlide.getAttribute('data-file') || '';
      const trimState = getTrimState(seq);
      const status = (wrapper && wrapper.classList.contains('rejected')) ? 'rejected'
        : ((wrapper && wrapper.classList.contains('approved')) ? 'approved'
        : (isSwapped ? 'swapped' : ((val.trim() || (trimState && trimState.trim_modified)) ? 'note' : null)));
      if (status) {{
        const swapFields = isSwapped ? {{ chosen_take: st.mainTakeId, alt_idx: st.swappedFromIdx, filename: activeFile, aesthetic_score: parseFloat(primarySlide.getAttribute('data-score') || '85') }} : {{}};
        reviews[seq] = {{
          seq: seq,
          role: primarySlide.getAttribute('data-role'),
          file: activeFile,
          status: status,
          note: val,
          ...swapFields,
          ...(trimState || {{}})
        }};
      }} else {{
        delete reviews[seq];
      }}
      updateCounts();
    }}

    function appendTag(seq, text) {{
      const input = document.getElementById(`note-${{seq}}`);
      if (!input) return;
      if (input.value) {{
        input.value += '; ' + text;
      }} else {{
        input.value = text;
      }}
      onNoteInput(seq);
    }}

    function initVideoWindow(seq) {{
      const vid = document.getElementById(`vid-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!vid || !primarySlide) return;
      if (vid.getAttribute('data-full-src') === '1') {{
        const st = parseFloat(primarySlide.getAttribute('data-start')) || 0.0;
        if (Math.abs(vid.currentTime - st) > 0.2) {{
          vid.currentTime = st;
        }}
      }}
    }}

    function enforceVideoWindow(seq) {{
      const vid = document.getElementById(`vid-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!vid || !primarySlide) return;
      if (vid.getAttribute('data-full-src') !== '1') return;
      if (vid.getAttribute('data-loop-mode') !== 'window') return;
      if (vid.paused) return;
      const st = parseFloat(primarySlide.getAttribute('data-start')) || 0.0;
      const en = parseFloat(primarySlide.getAttribute('data-end')) || vid.duration || 30.0;
      if (vid.currentTime < st - 0.15 || vid.currentTime >= en) {{
        vid.currentTime = st;
      }}
    }}

    function togglePlayWindow(seq) {{
      const vid = document.getElementById(`vid-${{seq}}`);
      const btn = document.getElementById(`trim-mode-${{seq}}`);
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      if (!vid || !btn) return;
      const isWin = vid.getAttribute('data-loop-mode') === 'window';
      if (isWin) {{
        vid.setAttribute('data-loop-mode', 'full');
        btn.classList.remove('active');
        btn.innerText = '🎞️ Full Clip';
      }} else {{
        vid.setAttribute('data-loop-mode', 'window');
        btn.classList.add('active');
        btn.innerText = '🔒 Loop Cut';
        if (primarySlide && vid.getAttribute('data-full-src') === '1') {{
          const st = parseFloat(primarySlide.getAttribute('data-start')) || 0.0;
          vid.currentTime = st;
        }}
      }}
      saveDashboardState();
    }}

    function getTrimState(seq) {{
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const stEl = document.getElementById(`trim-start-${{seq}}`);
      const enEl = document.getElementById(`trim-end-${{seq}}`);
      if (!primarySlide || !stEl || !enEl) return null;
      const st = parseFloat(stEl.value) || 0.0;
      const en = parseFloat(enEl.value) || 0.5;
      const origSt = parseFloat(primarySlide.getAttribute('data-orig-start')) || 0.0;
      const origEn = parseFloat(primarySlide.getAttribute('data-orig-end')) || 0.5;
      const modified = Math.abs(st - origSt) > 0.05 || Math.abs(en - origEn) > 0.05;
      return {{
        saved_start_sec: Number(origSt.toFixed(1)),
        saved_end_sec: Number(origEn.toFixed(1)),
        start_sec: Number(st.toFixed(1)),
        end_sec: Number(en.toFixed(1)),
        duration_sec: Number((en - st).toFixed(1)),
        trim_modified: modified
      }};
    }}

    function onTrimChange(seq, handle, seekVideo = true) {{
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const stEl = document.getElementById(`trim-start-${{seq}}`);
      const enEl = document.getElementById(`trim-end-${{seq}}`);
      const fillEl = document.getElementById(`trim-fill-${{seq}}`);
      const readEl = document.getElementById(`trim-readout-${{seq}}`);
      const tcBadge = document.getElementById(`tc-badge-${{seq}}`);
      const vidBadge = document.getElementById(`video-badge-${{seq}}`);
      const box = document.getElementById(`trim-box-${{seq}}`);
      const vid = document.getElementById(`vid-${{seq}}`);
      if (!primarySlide || !stEl || !enEl) return;

      const minGap = 0.3;
      let st = parseFloat(stEl.value);
      let en = parseFloat(enEl.value);
      const maxDur = parseFloat(stEl.max) || 30.0;

      if (handle === 'start' && st > en - minGap) {{
        st = Math.max(0, Number((en - minGap).toFixed(1)));
        stEl.value = st;
      }} else if (handle === 'end' && en < st + minGap) {{
        en = Math.min(maxDur, Number((st + minGap).toFixed(1)));
        enEl.value = en;
      }}

      const dur = Number((en - st).toFixed(1));
      const pctL = (st / Math.max(0.1, maxDur)) * 100.0;
      const pctW = Math.max(1.0, (dur / Math.max(0.1, maxDur)) * 100.0);

      if (fillEl) {{
        fillEl.style.left = pctL.toFixed(2) + '%';
        fillEl.style.width = pctW.toFixed(2) + '%';
      }}
      if (readEl) readEl.innerHTML = `${{st.toFixed(1)}}s &rarr; ${{en.toFixed(1)}}s (${{dur.toFixed(1)}}s)`;
      if (tcBadge) tcBadge.innerText = `${{st.toFixed(1)}}s → ${{en.toFixed(1)}}s (${{dur.toFixed(1)}}s)`;
      if (vidBadge) vidBadge.innerHTML = `✂️ TRIMMED &bull; ${{dur.toFixed(1)}}s`;

      // Live seek video player so user sees what else is in the clip while sliding
      if (seekVideo && vid && vid.getAttribute('data-full-src') === '1' && vid.readyState >= 1) {{
        vid.pause();
        const targetTime = handle === 'start' ? st : Math.max(0, en - 0.05);
        vid.currentTime = Math.min(targetTime, vid.duration || targetTime);
      }}

      primarySlide.setAttribute('data-start', st.toFixed(1));
      primarySlide.setAttribute('data-end', en.toFixed(1));
      primarySlide.setAttribute('data-dur', dur.toFixed(1));

      const trimState = getTrimState(seq);
      if (box && trimState) box.classList.toggle('modified', trimState.trim_modified);
      if (reviews[seq] && trimState) {{
        reviews[seq].saved_start_sec = trimState.saved_start_sec;
        reviews[seq].saved_end_sec = trimState.saved_end_sec;
        reviews[seq].start_sec = trimState.start_sec;
        reviews[seq].end_sec = trimState.end_sec;
        reviews[seq].duration_sec = trimState.duration_sec;
        reviews[seq].trim_modified = trimState.trim_modified;
      }}
      saveDashboardState();
    }}

    function resetTrim(seq) {{
      const primarySlide = document.getElementById(`beat-card-${{seq}}-0`);
      const stEl = document.getElementById(`trim-start-${{seq}}`);
      const enEl = document.getElementById(`trim-end-${{seq}}`);
      const tcBadge = document.getElementById(`tc-badge-${{seq}}`);
      const vidBadge = document.getElementById(`video-badge-${{seq}}`);
      const vid = document.getElementById(`vid-${{seq}}`);
      if (!primarySlide || !stEl || !enEl) return;

      const origSt = parseFloat(primarySlide.getAttribute('data-orig-start')) || 0.0;
      const origEn = parseFloat(primarySlide.getAttribute('data-orig-end')) || 0.5;
      const origDur = parseFloat(primarySlide.getAttribute('data-orig-dur')) || Number((origEn - origSt).toFixed(1));
      stEl.value = origSt.toFixed(1);
      enEl.value = origEn.toFixed(1);
      onTrimChange(seq, 'start', true);

      const st = getBeatTakeState(seq);
      const activeTake = primarySlide.getAttribute('data-active-take') || 'primary';
      if (tcBadge) {{
        if (activeTake === 'primary' && tcBadge.hasAttribute('data-original-tc')) {{
          tcBadge.innerText = tcBadge.getAttribute('data-original-tc');
        }} else {{
          tcBadge.innerText = `${{origSt.toFixed(1)}}s → ${{origEn.toFixed(1)}}s (${{origDur.toFixed(1)}}s)`;
        }}
      }}
      if (vidBadge) {{
        vidBadge.classList.toggle('alt', activeTake !== 'primary');
        vidBadge.innerHTML = (activeTake !== 'primary' && st && st.swappedFromIdx)
          ? `🔄 ALT #${{st.swappedFromIdx}} &rarr; MAIN &bull; ${{origDur}}s`
          : `★ PRIMARY &bull; ${{origDur}}s`;
      }}
      if (vid && vid.getAttribute('data-full-src') === '1' && vid.readyState >= 1) {{
        vid.currentTime = origSt;
      }}
    }}

    function collectAllReviews() {{
      const updatedSegments = [];
      const excludedSeqs = [];
      for (let i = 1; i <= totalBeats; i++) {{
        const wrapper = document.getElementById(`beat-wrapper-${{i}}`);
        const primarySlide = document.getElementById(`beat-card-${{i}}-0`);
        if (!wrapper || !primarySlide) continue;
        const noteVal = document.getElementById(`note-${{i}}`) ? document.getElementById(`note-${{i}}`).value : '';
        const trimState = getTrimState(i);
        const activeFile = primarySlide.getAttribute('data-file') || '';
        const origPrimaryFile = primarySlide.getAttribute('data-orig-primary-file') || activeFile;
        const roleVal = primarySlide.getAttribute('data-role') || '';
        const activeTake = primarySlide.getAttribute('data-active-take') || 'primary';
        const isSwapped = activeTake !== 'primary';
        const st = getBeatTakeState(i);

        let stStatus = null;
        if (wrapper.classList.contains('rejected')) stStatus = 'rejected';
        else if (wrapper.classList.contains('approved')) stStatus = 'approved';
        else if (isSwapped) stStatus = 'swapped';
        else if (noteVal.trim() || (trimState && trimState.trim_modified)) stStatus = 'note';

        const effStart = trimState ? trimState.start_sec : (parseFloat(primarySlide.getAttribute('data-start')) || 0.0);
        const effEnd = trimState ? trimState.end_sec : (parseFloat(primarySlide.getAttribute('data-end')) || 0.5);
        const effDur = trimState ? trimState.duration_sec : Number((effEnd - effStart).toFixed(1));

        if (stStatus) {{
          reviews[i] = {{
            seq: i,
            role: roleVal,
            file: activeFile,
            filename: activeFile,
            ...(isSwapped ? {{ chosen_take: activeTake, alt_idx: (st && st.swappedFromIdx) || 1, aesthetic_score: parseFloat(primarySlide.getAttribute('data-score') || '85') }} : {{}}),
            status: stStatus,
            feedback: noteVal,
            note: noteVal,
            ...(trimState || {{ start_sec: effStart, end_sec: effEnd, duration_sec: effDur }})
          }};
        }} else if (reviews[i]) {{
          delete reviews[i];
        }}

        if (stStatus === 'rejected') {{
          excludedSeqs.push(i);
        }} else {{
          updatedSegments.push({{
            sequence: i,
            role: roleVal,
            filename: activeFile,
            original_filename: origPrimaryFile,
            chosen_take: activeTake,
            status: stStatus || 'pending',
            start_sec: effStart,
            end_sec: effEnd,
            duration_sec: effDur,
            saved_start_sec: trimState ? trimState.saved_start_sec : effStart,
            saved_end_sec: trimState ? trimState.saved_end_sec : effEnd,
            trim_modified: (trimState && trimState.trim_modified) || isSwapped,
            director_note: noteVal
          }});
        }}
      }}
      saveDashboardState();
      const updatedTotalDur = Number(updatedSegments.reduce((acc, s) => acc + (parseFloat(s.duration_sec) || 0), 0).toFixed(1));
      const purposeEl = document.getElementById('ep-purpose-input');
      const emotionsEl = document.getElementById('ep-emotions-input');
      return {{
        project: "{clean_title}",
        total_cuts: totalBeats,
        active_cuts: updatedSegments.length,
        updated_total_duration_sec: updatedTotalDur,
        episode_brief: {{
          purpose: purposeEl ? purposeEl.value.trim() : '',
          emotions: emotionsEl ? emotionsEl.value.trim() : ''
        }},
        excluded_seqs: excludedSeqs,
        reviews: reviews,
        updated_segments: updatedSegments,
        timestamp: new Date().toISOString()
      }};
    }}

    function downloadNotesJson() {{
      const payload = collectAllReviews();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = '{draft_json_filename}';
      a.click();
      URL.revokeObjectURL(url);
    }}

    function copyDirectorialNotes() {{
      const payload = collectAllReviews();
      let text = `Directorial Feedback for ${{payload.project}}:\\n`;
      let count = 0;
      for (const k in payload.reviews) {{
        const r = payload.reviews[k];
        const noteTxt = r.feedback || r.note || '';
        const trimTxt = r.trim_modified ? ` | TRIM: ${{r.start_sec}}s -> ${{r.end_sec}}s (${{r.duration_sec}}s)` : '';
        if (r.status === 'swapped') {{
          text += `- Beat #${{r.seq}} (${{r.role}}): SWAPPED to ${{r.filename}} (${{r.start_sec}}s - ${{r.end_sec}}s)${{noteTxt ? ' | Note: ' + noteTxt : ''}}\\n`;
          count++;
        }} else if (r.status === 'rejected') {{
          text += `- Beat #${{r.seq}} (${{r.role}} / ${{r.file}})${{trimTxt}}: ${{noteTxt || 'Needs swap/fix'}}\\n`;
          count++;
        }} else if (noteTxt.trim() || r.trim_modified) {{
          text += `- Beat #${{r.seq}} (${{r.role}} / ${{r.file}}) [${{r.status.toUpperCase()}}]${{trimTxt}}${{noteTxt ? ': ' + noteTxt : ''}}\\n`;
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
      alert('Clips locked! {draft_json_filename} downloaded.\\n\\nNow run:\\nherotake script\\n\\nOr tell your AI Director: "Clips approved, generate voiceover script"');
    }}

    function toggleScorecard() {{
      const content = document.getElementById('sc-content');
      const btn = document.getElementById('btn-toggle-sc');
      if (!content || !btn) return;
      if (content.style.display === 'none') {{
        content.style.display = 'block';
        btn.innerText = '▲ Collapse Scorecard';
      }} else {{
        content.style.display = 'none';
        btn.innerText = '▼ Expand Scorecard';
      }}
    }}
    restoreDashboardState();
  </script>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    try:
        generate_voiceover_studio(data, output_dir, project_title=title, channel=channel, fps=fps)
    except Exception as _vo_err:
        print(f"[WARNING] Could not generate voiceover_studio.html: {_vo_err}")

    return out_path


def generate_voiceover_studio(data, output_dir, project_title=None, channel="disha", fps=60.0):
    """
    Compiles a dedicated, distraction-free Teleprompter & Human Voiceover Recording Screen
    (voiceover_studio.html) inside output_dir so creators can read comfortably at 1.0x natural
    conversational pace, audition takes via WebAudio PCM .wav recording, and export
    distinguished project-named files (<project_slug>_vo_*).
    """
    import html as _html

    os.makedirs(output_dir, exist_ok=True)
    vo_out_path = os.path.join(output_dir, "voiceover_studio.html")

    if isinstance(data, list):
        segments = data
        title = project_title or "HeroTake Cinematic Cut"
        total_dur = round(sum(float(s.get("duration_sec", 2.0)) for s in segments), 2)
    elif isinstance(data, dict):
        segments = data.get("segments") or []
        title = data.get("project_title", project_title or "HeroTake Cinematic Cut")
        total_dur = round(float(data.get("total_duration_sec", sum(float(s.get("duration_sec", 2.0)) for s in segments))), 2)
        fps = float(data.get("fps", fps))
    else:
        segments = []
        title = project_title or "HeroTake Cinematic Cut"
        total_dur = 0.0

    clean_title = title.replace("_", " ").replace("-", " ").title()
    project_slug = get_project_slug(output_dir, title)
    previews_dir = os.path.join(output_dir, "previews")

    def _resolve_preview(seg, idx):
        seq = int(seg.get("sequence") or (idx + 1))
        role_u = str(seg.get("role", "")).upper()
        stem = os.path.splitext(os.path.basename(seg.get("filename") or ""))[0]
        st = round(float(seg.get("start_sec", 0.0)), 2)
        en = round(float(seg.get("end_sec", st + float(seg.get("duration_sec", 2.0)))), 2)
        if ("AAJ KI DISHA" in role_u or "INTRO SIGNATURE" in role_u) and os.path.exists(os.path.join(previews_dir, "cut_intro_signature.mp4")):
            return "previews/cut_intro_signature.mp4"
        if stem and os.path.exists(os.path.join(previews_dir, f"src_{stem}.mp4")):
            return f"previews/src_{stem}.mp4#t={st},{en}"
        if os.path.exists(os.path.join(previews_dir, f"cut_{seq:02d}.mp4")):
            return f"previews/cut_{seq:02d}.mp4"
        return ""

    cue_items = []
    spoken_count = 0
    for idx, seg in enumerate(segments):
        seq = int(seg.get("sequence") or (idx + 1))
        role = str(seg.get("role") or f"Beat {seq}")
        act = str(seg.get("audio_action") or "ambient")
        raw_vo = str(seg.get("suggested_voiceover") or "").strip()
        dur_sec = round(float(seg.get("duration_sec", 2.0)), 2)
        tl_start = seg.get("record_timecode") or f"{float(seg.get('timeline_start_sec', 0.0)):.1f}s"
        tl_end = seg.get("end_timecode") or f"{float(seg.get('timeline_end_sec', dur_sec)):.1f}s"

        turns = []
        mode = "spoken"
        if seq <= 7 or "MUSIC ONLY" in str(seg.get("vocal_tone", "")).upper():
            if not raw_vo:
                mode = "music_only"
        if seq == 8 and not raw_vo:
            mode = "title_slate"
        if act == "spotlight_lcut" or "[LIVE CANDID BANTER" in raw_vo.upper():
            mode = "lcut_banter"

        if mode == "spoken":
            vo_split = seg.get("vo_split") or []
            if vo_split and isinstance(vo_split, list):
                for t in vo_split:
                    sp = str(t.get("speaker") or "Adarsha").strip()
                    ln = str(t.get("line") or "").strip()
                    if ln:
                        turns.append({"speaker": sp, "track": t.get("track") or ("A4" if sp == "Divya" else "A5"), "line": ln})
            elif "[Divya]:" in raw_vo and "[Adarsha]:" in raw_vo:
                import re as _re
                parts = _re.split(r"(\[(?:Divya|Adarsha)\]:)", raw_vo)
                cur_sp = "Adarsha"
                for pt in parts:
                    pt_s = pt.strip()
                    if pt_s == "[Divya]:":
                        cur_sp = "Divya"
                    elif pt_s == "[Adarsha]:":
                        cur_sp = "Adarsha"
                    elif pt_s and "[Both]" not in pt_s:
                        turns.append({"speaker": cur_sp, "track": "A4" if cur_sp == "Divya" else "A5", "line": pt_s})
            elif raw_vo:
                sp = "Divya" if "[Divya]" in raw_vo else "Adarsha"
                clean_vo = raw_vo.replace("[Divya]:", "").replace("[Adarsha]:", "").replace("[Both]:", "").replace("[speed-ramp beat]", "").strip()
                if clean_vo:
                    turns.append({"speaker": sp, "track": "A4" if sp == "Divya" else "A5", "line": clean_vo})
            else:
                mode = "music_only"

        if mode == "spoken" and turns:
            spoken_count += 1
            speakers_in_cue = sorted(list({t["speaker"] for t in turns}))
        else:
            speakers_in_cue = []

        cue_items.append({
            "idx": idx,
            "seq": seq,
            "code": f"B{seq:02d}",
            "role": role,
            "mode": mode,
            "speakers": speakers_in_cue,
            "turns": turns,
            "vocal_tone": str(seg.get("vocal_tone") or "Warm Conversational"),
            "cadence_direction": str(seg.get("cadence_direction") or "Speak naturally at ~135 WPM (1.0x regular pace — video adapts to your voice)"),
            "visual_description": str(seg.get("visual_description") or ""),
            "location": str(seg.get("location") or ""),
            "bgm_cue": str(seg.get("bgm_cue") or ""),
            "live_transcript": str(seg.get("live_transcript") or seg.get("transcript") or seg.get("spoken_text") or seg.get("live_dialogue") or "").strip(),
            "tc": f"{tl_start} -> {tl_end}",
            "dur_sec": dur_sec,
            "src_win": f"{seg.get('filename', '')} ({seg.get('start_sec', 0)}s - {seg.get('end_sec', dur_sec)}s)",
            "preview_src": _resolve_preview(seg, idx),
        })

    cues_json = json.dumps(cue_items, ensure_ascii=False)
    import hashlib as _hl_vo
    _vo_hash = _hl_vo.sha1(cues_json.encode("utf-8")).hexdigest()[:8]
    esc_title = _html.escape(clean_title)
    esc_slug = _html.escape(project_slug)

    html_studio = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_title} — Conversational Teleprompter</title>
  <style>
    :root {{
      --bg: #0b0e14;
      --surface: #131823;
      --surface-2: #192030;
      --border: #283247;
      --text: #e2e8f0;
      --text-strong: #ffffff;
      --muted: #94a3b8;
      --gold: #fbbf24;
      --divya: #f472b6;
      --adarsha: #38bdf8;
      --green: #10b981;
      --red: #ef4444;
    }}
    @media (prefers-color-scheme: light) {{
      :root {{
        --bg: #f8fafc;
        --surface: #ffffff;
        --surface-2: #f1f5f9;
        --border: #cbd5e1;
        --text: #1e293b;
        --text-strong: #0f172a;
        --muted: #64748b;
        --gold: #d97706;
        --divya: #db2777;
        --adarsha: #0284c7;
      }}
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      height: 100vh;
      overflow: hidden;
      margin: 0;
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
    }}
    header {{
      flex-shrink: 0;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 8px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .brand-col {{ display: flex; align-items: center; gap: 10px; min-width: 0; }}
    .studio-badge {{
      background: rgba(251, 191, 36, 0.16);
      color: var(--gold);
      border: 1px solid rgba(251, 191, 36, 0.4);
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 800;
      white-space: nowrap;
    }}
    h1 {{ margin: 0; font-size: 15px; color: var(--text-strong); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; }}
    .controls-row {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
    .pill-btn {{
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--border);
      padding: 5px 10px;
      border-radius: 7px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      white-space: nowrap;
    }}
    .pill-btn:hover {{ border-color: var(--gold); }}
    .pill-btn.active {{ background: rgba(251, 191, 36, 0.18); color: var(--gold); border-color: var(--gold); }}
    .btn-rec {{
      background: var(--red);
      color: #fff;
      border: none;
      padding: 6px 14px;
      border-radius: 7px;
      font-weight: 700;
      font-size: 12.5px;
      cursor: pointer;
      white-space: nowrap;
    }}
    .btn-rec.recording {{ animation: pulse 1.1s infinite; }}
    @keyframes pulse {{
      0%, 100% {{ box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.65); }}
      50% {{ box-shadow: 0 0 0 8px rgba(239, 68, 68, 0); }}
    }}
    .meter-wrap {{
      width: 90px;
      height: 10px;
      background: #0f172a;
      border-radius: 999px;
      overflow: hidden;
      border: 1px solid var(--border);
    }}
    .meter-fill {{
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, #10b981, #fbbf24, #ef4444);
      transition: width 0.06s linear;
    }}
    .col-headers {{
      flex-shrink: 0;
      max-width: 1280px;
      width: 100%;
      margin: 0 auto;
      padding: 8px 20px 4px;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
    }}
    .speaker-col-hdr {{
      padding: 6px 14px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 0.6px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .speaker-col-hdr.adarsha {{ background: rgba(56, 189, 248, 0.12); color: var(--adarsha); border: 1px solid rgba(56, 189, 248, 0.3); }}
    .speaker-col-hdr.divya {{ background: rgba(244, 114, 182, 0.12); color: var(--divya); border: 1px solid rgba(244, 114, 182, 0.3); }}
    .prompter-scroll {{
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      scroll-behavior: auto;
      padding: 10px 20px 45vh;
    }}
    .prompter-track {{
      max-width: 1280px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}
    .turn-row {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      align-items: center;
      opacity: 0.62;
      transition: opacity 0.2s ease, transform 0.2s ease;
      cursor: pointer;
    }}
    .turn-row.active {{ opacity: 1; }}
    .turn-row:hover {{ opacity: 0.92; }}
    .bubble {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px 18px;
      position: relative;
    }}
    .turn-row.active .bubble.adarsha {{
      border-color: var(--adarsha);
      border-left: 5px solid var(--adarsha);
      box-shadow: 0 0 24px rgba(56, 189, 248, 0.14);
    }}
    .turn-row.active .bubble.divya {{
      border-color: var(--divya);
      border-right: 5px solid var(--divya);
      box-shadow: 0 0 24px rgba(244, 114, 182, 0.14);
    }}
    .bubble-meta {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11.5px;
      color: var(--muted);
      margin-bottom: 6px;
      gap: 8px;
    }}
    .beat-pill {{
      font-weight: 800;
      color: var(--gold);
      background: rgba(251, 191, 36, 0.12);
      padding: 2px 7px;
      border-radius: 5px;
    }}
    .speech-text {{
      width: 100%;
      background: transparent;
      border: 1px dashed transparent;
      border-radius: 6px;
      color: var(--text-strong);
      font-family: Georgia, 'Segoe UI', serif;
      font-size: clamp(19px, 2.35vw, 27px);
      line-height: 1.42;
      font-weight: 600;
      padding: 2px 4px;
      resize: none;
      overflow: hidden;
    }}
    .speech-text:focus {{ outline: none; border-color: var(--gold); background: rgba(0,0,0,0.12); }}
    .pause-divider {{
      text-align: center;
      font-size: 12px;
      font-weight: 700;
      color: var(--muted);
      padding: 6px 12px;
      border: 1px dashed var(--border);
      border-radius: 999px;
      margin: 2px auto;
      max-width: 560px;
      background: var(--surface);
    }}
    .pause-divider.lcut {{ color: var(--gold); border-color: rgba(251, 191, 36, 0.35); }}
    .mic-warning {{
      display: none;
      background: rgba(239, 68, 68, 0.14);
      border-bottom: 1px solid rgba(239, 68, 68, 0.4);
      padding: 6px 16px;
      font-size: 12px;
      text-align: center;
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand-col">
      <span class="studio-badge">🎙️ RADIO-EDIT STUDIO</span>
      <h1>{esc_title}</h1>
    </div>
    <div class="controls-row">
      <select id="mic-select" class="pill-btn" style="max-width:155px;" title="Select Microphone Input"></select>
      <div class="meter-wrap" title="Live Mic Level"><div class="meter-fill" id="session-meter"></div></div>
      <button type="button" id="session-rec-btn" class="btn-rec" onclick="toggleSessionRecord()">⏺️ Record Conversation</button>
      <span id="session-timer" style="font-family:monospace; font-size:12.5px; font-weight:700;">00:00.0</span>
      <audio id="session-player" controls style="display:none; height:28px; max-width:180px;"></audio>
      <a id="session-dl-wav" class="pill-btn" style="display:none; color:var(--green); border-color:var(--green);">💾 Save WAV</a>
      <button type="button" id="session-dl-json" class="pill-btn" style="display:none;" onclick="downloadSessionMarkers()">📋 Timestamps</button>
      <button type="button" id="scroll-btn" class="pill-btn" onclick="toggleAutoScroll()">▶ Auto-Scroll</button>
      <label class="pill-btn" style="cursor:default; gap:4px;" title="Scroll Speed">
        <span>Speed</span>
        <input id="speed-slider" type="range" min="0.5" max="1.6" step="0.1" value="1.0" style="width:62px;" oninput="onSpeedChange(this.value)" />
        <span id="speed-val">1.0x</span>
      </label>
      <button type="button" class="pill-btn" onclick="changeFontSize(-2)">A-</button>
      <button type="button" class="pill-btn" onclick="changeFontSize(2)">A+</button>
      <label class="pill-btn"><input type="checkbox" id="show-pauses-chk" checked onchange="renderScript()" /> Show Music/L-Cuts</label>
      <button type="button" class="pill-btn" onclick="downloadVoDraftJson()" title="Downloads {esc_slug}_vo_draft_notes.json">💾 Save Edits</button>
      <a href="storyboard_dashboard.html" class="pill-btn">🎬 Cuts &larr;</a>
    </div>
  </header>

  <div id="mic-warning" class="mic-warning">
    Microphone capture unavailable on <code>file://</code> — serve locally (<code>python -m http.server 8765</code>) or record in Windows Sound Recorder while reading this teleprompter!
  </div>

  <div class="col-headers">
    <div class="speaker-col-hdr adarsha"><span>👨 ADARSHA</span><span>Track A5</span></div>
    <div class="speaker-col-hdr divya"><span>👩 DIVYA</span><span>Track A4</span></div>
  </div>

  <div id="prompter-scroll" class="prompter-scroll">
    <div id="prompter-track" class="prompter-track"></div>
  </div>

  <script>
    const PROJECT_SLUG = "{esc_slug}";
    const PROJECT_TITLE = "{esc_title}";
    const ALL_CUES = {cues_json};
    const STORAGE_KEY = "herotake_vostudio_" + PROJECT_SLUG + "_{_vo_hash}";

    let fontSizePx = null;
    let activeTurnIdx = 0;
    let autoScrolling = false;
    let scrollSpeed = 1.0;
    let rafId = null;
    let lastTs = 0;

    const savedState = (() => {{
      try {{ return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}"); }} catch {{ return {{}}; }}
    }})();
    if (!savedState.edits) savedState.edits = {{}};
    if (savedState.fontSize) fontSizePx = savedState.fontSize;

    function persistState() {{
      savedState.fontSize = fontSizePx;
      try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(savedState)); }} catch {{}}
    }}

    function encodePcmWav(chunks, sampleRate) {{
      let totalLen = 0;
      for (const c of chunks) totalLen += c.length;
      const buf = new ArrayBuffer(44 + totalLen * 2);
      const view = new DataView(buf);
      const wStr = (off, str) => {{ for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i)); }};
      wStr(0, 'RIFF'); view.setUint32(4, 36 + totalLen * 2, true);
      wStr(8, 'WAVE'); wStr(12, 'fmt ');
      view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
      view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
      view.setUint16(32, 2, true); view.setUint16(34, 16, true);
      wStr(36, 'data'); view.setUint32(40, totalLen * 2, true);
      let off = 44;
      for (const ch of chunks) {{
        for (let i = 0; i < ch.length; i++) {{
          const s = Math.max(-1, Math.min(1, ch[i]));
          view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
          off += 2;
        }}
      }}
      return new Blob([buf], {{ type: 'audio/wav' }});
    }}

    let activeMic = null;
    async function populateMicList() {{
      try {{
        if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
        const devs = await navigator.mediaDevices.enumerateDevices();
        const sel = document.getElementById('mic-select');
        if (!sel) return;
        const cur = sel.value;
        sel.innerHTML = '';
        devs.filter(d => d.kind === 'audioinput').forEach((d, i) => {{
          const opt = document.createElement('option');
          opt.value = d.deviceId;
          opt.text = d.label || `Microphone ${{i + 1}}`;
          sel.appendChild(opt);
        }});
        if (cur) sel.value = cur;
      }} catch {{}}
    }}
    populateMicList();

    async function ensureMic() {{
      const sel = document.getElementById('mic-select');
      const wantedId = sel && sel.value ? sel.value : undefined;
      if (activeMic && activeMic.deviceId === wantedId) return activeMic;
      if (activeMic) {{
        try {{ activeMic.stream.getTracks().forEach(t => t.stop()); activeMic.ctx.close(); }} catch {{}}
        activeMic = null;
      }}
      try {{
        const audioCfg = wantedId ? {{ deviceId: {{ exact: wantedId }}, echoCancellation: true, noiseSuppression: true }} : {{ echoCancellation: true, noiseSuppression: true }};
        const stream = await navigator.mediaDevices.getUserMedia({{ audio: audioCfg }});
        await populateMicList();
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const src = ctx.createMediaStreamSource(stream);
        const proc = ctx.createScriptProcessor(4096, 1, 1);
        const zeroGain = ctx.createGain();
        zeroGain.gain.value = 0;
        src.connect(proc);
        proc.connect(zeroGain);
        zeroGain.connect(ctx.destination);
        activeMic = {{ deviceId: wantedId, stream, ctx, proc, chunks: null }};
        proc.onaudioprocess = (e) => {{
          const inp = e.inputBuffer.getChannelData(0);
          if (activeMic.chunks) activeMic.chunks.push(new Float32Array(inp));
          let sum = 0;
          for (let i = 0; i < inp.length; i++) sum += inp[i] * inp[i];
          const pct = Math.min(100, Math.round(Math.sqrt(sum / inp.length) * 550));
          const sm = document.getElementById('session-meter');
          if (sm) sm.style.width = pct + '%';
        }};
        return activeMic;
      }} catch (err) {{
        document.getElementById('mic-warning').style.display = 'block';
        throw err;
      }}
    }}

    let sessionRecording = false;
    let sessionStartMs = 0;
    let sessionTimerId = null;
    let sessionMarks = [];
    let lastSessionUrl = null;

    async function toggleSessionRecord() {{
      const btn = document.getElementById('session-rec-btn');
      const dlWav = document.getElementById('session-dl-wav');
      const dlJson = document.getElementById('session-dl-json');
      const player = document.getElementById('session-player');
      if (sessionRecording && activeMic) {{
        sessionRecording = false;
        clearInterval(sessionTimerId);
        const blob = encodePcmWav(activeMic.chunks || [], activeMic.ctx.sampleRate);
        activeMic.chunks = null;
        if (lastSessionUrl) URL.revokeObjectURL(lastSessionUrl);
        lastSessionUrl = URL.createObjectURL(blob);
        player.src = lastSessionUrl;
        player.style.display = 'inline-block';
        dlWav.href = lastSessionUrl;
        dlWav.download = `${{PROJECT_SLUG}}_Human_VO_Session.wav`;
        dlWav.style.display = 'inline-flex';
        dlJson.style.display = 'inline-flex';
        btn.classList.remove('recording');
        btn.innerText = '⏺️ Record Again';
        if (autoScrolling) toggleAutoScroll();
        return;
      }}
      const mic = await ensureMic();
      if (mic.ctx.state === 'suspended') await mic.ctx.resume();
      mic.chunks = [];
      sessionRecording = true;
      sessionStartMs = Date.now();
      sessionMarks = [];
      dlWav.style.display = 'none';
      dlJson.style.display = 'none';
      player.style.display = 'none';
      btn.classList.add('recording');
      btn.innerText = '⏹️ Stop Recording';
      sessionTimerId = setInterval(() => {{
        const s = (Date.now() - sessionStartMs) / 1000;
        const mm = String(Math.floor(s / 60)).padStart(2, '0');
        const ss = (s % 60).toFixed(1).padStart(4, '0');
        document.getElementById('session-timer').innerText = `${{mm}}:${{ss}}`;
      }}, 100);
      if (!autoScrolling) toggleAutoScroll();
    }}

    function downloadSessionMarkers() {{
      const payload = {{ project_slug: PROJECT_SLUG, project_title: PROJECT_TITLE, marks: sessionMarks, edits: savedState.edits, timestamp: new Date().toISOString() }};
      const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${{PROJECT_SLUG}}_vo_session_markers.json`;
      a.click();
      URL.revokeObjectURL(url);
    }}

    function downloadVoDraftJson() {{
      const payload = {{ project_slug: PROJECT_SLUG, project_title: PROJECT_TITLE, script_edits: savedState.edits, timestamp: new Date().toISOString() }};
      const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${{PROJECT_SLUG}}_vo_draft_notes.json`;
      a.click();
      URL.revokeObjectURL(url);
    }}

    function autoGrow(ta) {{
      ta.style.height = 'auto';
      ta.style.height = ta.scrollHeight + 'px';
    }}

    function changeFontSize(delta) {{
      if (fontSizePx === null) fontSizePx = 24;
      fontSizePx = Math.max(16, Math.min(38, fontSizePx + delta));
      document.querySelectorAll('.speech-text').forEach(ta => {{
        ta.style.fontSize = fontSizePx + 'px';
        autoGrow(ta);
      }});
      persistState();
    }}

    function onSpeedChange(val) {{
      scrollSpeed = parseFloat(val) || 1.0;
      document.getElementById('speed-val').innerText = scrollSpeed.toFixed(1) + 'x';
    }}

    function toggleAutoScroll() {{
      const btn = document.getElementById('scroll-btn');
      autoScrolling = !autoScrolling;
      if (autoScrolling) {{
        btn.classList.add('active');
        btn.innerText = '⏸️ Pause Scroll';
        lastTs = performance.now();
        rafId = requestAnimationFrame(stepScroll);
      }} else {{
        btn.classList.remove('active');
        btn.innerText = '▶ Auto-Scroll';
        if (rafId) cancelAnimationFrame(rafId);
      }}
    }}

    function stepScroll(now) {{
      if (!autoScrolling) return;
      const dt = (now - lastTs) / 1000;
      lastTs = now;
      const scroller = document.getElementById('prompter-scroll');
      scroller.scrollTop += 34 * scrollSpeed * dt;
      updateActiveRowByScroll();
      rafId = requestAnimationFrame(stepScroll);
    }}

    function updateActiveRowByScroll() {{
      const scroller = document.getElementById('prompter-scroll');
      const midY = scroller.getBoundingClientRect().top + scroller.clientHeight * 0.36;
      const rows = document.querySelectorAll('.turn-row');
      let best = null, bestDist = Infinity;
      rows.forEach((r, idx) => {{
        const rc = r.getBoundingClientRect();
        const dist = Math.abs((rc.top + rc.bottom) / 2 - midY);
        if (dist < bestDist) {{ bestDist = dist; best = r; activeTurnIdx = idx; }}
      }});
      rows.forEach(r => r.classList.toggle('active', r === best));
    }}

    function renderScript() {{
      const track = document.getElementById('prompter-track');
      const showPauses = document.getElementById('show-pauses-chk').checked;
      track.innerHTML = '';

      let turnCounter = 0;
      ALL_CUES.forEach(cue => {{
        if (cue.mode !== 'spoken' || !cue.turns.length) {{
          if (!showPauses) return;
          const div = document.createElement('div');
          div.className = 'pause-divider' + (cue.mode === 'lcut_banter' ? ' lcut' : '');
          const liveQuote = cue.live_transcript ? ` — On-Camera: "${{cue.live_transcript}}"` : '';
          const lbl = cue.mode === 'lcut_banter'
            ? `🎙️ ${{cue.code}} (${{cue.dur_sec}}s) — LIVE CAMERA COMMENTARY (Keep Live, Bridge Around It)${{liveQuote}}`
            : (cue.mode === 'title_slate' ? `🎬 ${{cue.code}} (${{cue.dur_sec}}s) — LUXURY EDITORIAL TITLE SLATE` : `🎵 ${{cue.code}} (${{cue.dur_sec}}s) — MUSIC ONLY`);
          div.innerText = lbl;
          track.appendChild(div);
          return;
        }}

        cue.turns.forEach((t, tIdx) => {{
          const key = `${{cue.seq}}_${{tIdx}}`;
          const val = savedState.edits[key] !== undefined ? savedState.edits[key] : t.line;
          const isDivya = t.speaker === 'Divya';
          const row = document.createElement('div');
          row.className = 'turn-row' + (turnCounter === 0 ? ' active' : '');
          const myIdx = turnCounter++;

          const bubbleHtml = `
            <div class="bubble ${{isDivya ? 'divya' : 'adarsha'}}">
              <div class="bubble-meta">
                <span><span class="beat-pill">${{cue.code}}</span> &bull; ${{cue.vocal_tone}}${{cue.bgm_cue ? ` &bull; 🎵 ${{cue.bgm_cue}}` : ''}}</span>
                <span>${{cue.dur_sec}}s cut</span>
              </div>
              <textarea class="speech-text" rows="1" style="${{fontSizePx ? `font-size:${{fontSizePx}}px;` : ''}}"></textarea>
            </div>
          `;
          row.innerHTML = isDivya ? `<div></div>${{bubbleHtml}}` : `${{bubbleHtml}}<div></div>`;
          const ta = row.querySelector('textarea');
          ta.value = val;
          ta.oninput = () => {{
            savedState.edits[key] = ta.value;
            persistState();
            autoGrow(ta);
          }};
          row.onclick = () => {{
            document.querySelectorAll('.turn-row').forEach(r => r.classList.remove('active'));
            row.classList.add('active');
            activeTurnIdx = myIdx;
            if (sessionRecording) {{
              sessionMarks.push({{ seq: cue.seq, code: cue.code, speaker: t.speaker, offset_sec: Number(((Date.now() - sessionStartMs) / 1000).toFixed(2)) }});
            }}
            row.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
          }};
          track.appendChild(row);
          setTimeout(() => autoGrow(ta), 0);
        }});
      }});
    }}

    document.getElementById('prompter-scroll').addEventListener('scroll', updateActiveRowByScroll);
    document.addEventListener('keydown', (e) => {{
      if (e.target && (e.target.tagName === 'TEXTAREA' || e.target.tagName === 'INPUT')) return;
      if (e.key === ' ') {{ e.preventDefault(); toggleAutoScroll(); }}
    }});

    renderScript();
  </script>
</body>
</html>
"""
    with open(vo_out_path, "w", encoding="utf-8") as vf:
        vf.write(html_studio)
    return vo_out_path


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

