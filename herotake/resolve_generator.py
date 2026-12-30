import os
import sys
import json
import shutil
import xml.etree.ElementTree as ET
from xml.dom import minidom
from urllib.parse import quote

try:
    from .analyzer import sec_to_smpte_timecode, sec_to_frame_number, get_clip_metadata
except ImportError:
    from herotake.analyzer import sec_to_smpte_timecode, sec_to_frame_number
    try:
        from herotake.analyzer import get_clip_metadata
    except Exception:
        get_clip_metadata = None

def to_fcpxml_url(file_path):
    """
    Encodes file path into valid FCPXML file URI with percent-encoded spaces and UTF-8 characters.
    Uses 'file://localhost/C:/...' format for guaranteed DaVinci Resolve Windows compatibility.
    """
    abs_path = os.path.abspath(file_path).replace(os.sep, "/")
    if len(abs_path) >= 2 and abs_path[1] == ':':
        abs_path = abs_path[0].upper() + abs_path[1:]
    abs_path = abs_path.lstrip("/")
    return "file://localhost/" + quote(abs_path, safe="/:")

def format_fcpxml_time(frames, fps=30):
    """
    Formats frames into standard FCPXML rational time string, e.g. '150/30s'.
    """
    int_fps = int(round(fps)) if round(fps) > 0 else 30
    return f"{int(frames)}/{int_fps}s"

def format_srt_time(seconds):
    """Formats float seconds into SRT timestamp: HH:MM:SS,mmm"""
    total_ms = int(round(seconds * 1000.0))
    ms = total_ms % 1000
    total_secs = total_ms // 1000
    ss = total_secs % 60
    mm = (total_secs // 60) % 60
    hh = total_secs // 3600
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

def generate_srt_subtitles(timeline_cfg, output_filepath, fps=30):
    """
    Generates a standard SubRip (.srt) subtitle file matching spoken voiceover dialogue,
    allowing 1-click Subtitle track import into DaVinci Resolve with global font controls.
    """
    int_fps = int(round(fps)) if round(fps) > 0 else 30
    lines = []
    
    segments = timeline_cfg.get("segments", [])
    overlays = timeline_cfg.get("overlays", [])
    
    current_time_sec = 0.0
    counter = 1
    
    for idx, seg in enumerate(segments):
        dur_sec = seg.get("duration_frames", int_fps * 5) / float(int_fps)
        vo_line = seg.get("voiceover_line") or seg.get("suggested_voiceover")
        
        st_sec = current_time_sec
        et_sec = current_time_sec + dur_sec
        
        if vo_line:
            text = vo_line.strip()
        else:
            matching_ov = next((o for o in overlays if o.get("sequence") == seg.get("sequence")), None)
            if matching_ov:
                headline = matching_ov.get("headline", "")
                subline = matching_ov.get("subline", "")
                text = f"{headline} {subline}".strip()
            else:
                text = seg.get("scene_description", "Highlight scene")
                
        lines.append(str(counter))
        lines.append(f"{format_srt_time(st_sec)} --> {format_srt_time(et_sec)}")
        lines.append(text)
        lines.append("")
        counter += 1
        
        current_time_sec += dur_sec
        
    with open(output_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return output_filepath

def generate_edl_markers(markers, output_filepath, fps=60.0, base_hour=0):
    """
    Generates a CMX 3600 EDL file formatted specifically for DaVinci Resolve Timeline Markers.
    Allows 1-click import into DaVinci Resolve via:
    Right-click Timeline in Media Pool > Timelines > Import > Timeline Markers from EDL...
    """
    int_fps = int(round(fps)) if round(fps) > 0 else 60
    lines = [
        "TITLE: Timeline_Markers",
        "FCM: NON-DROP FRAME",
        ""
    ]
    sorted_markers = sorted(markers, key=lambda x: int(x.get("frame", 0)))
    for idx, m in enumerate(sorted_markers, 1):
        f = int(m.get("frame", 0))
        color = m.get("color", "Cyan")
        name = m.get("name", "Marker")
        note = m.get("note", "").replace("\n", " - ")
        dur = int(m.get("duration", 1))
        
        # Format timecodes
        total_sec = f // int_fps
        rem_frames = f % int_fps
        hh = base_hour + (total_sec // 3600)
        mm = (total_sec % 3600) // 60
        ss = total_sec % 60
        tc_in = f"{hh:02d}:{mm:02d}:{ss:02d}:{rem_frames:02d}"
        
        # Out timecode
        out_f = f + max(1, dur)
        out_sec = out_f // int_fps
        out_rem = out_f % int_fps
        out_hh = base_hour + (out_sec // 3600)
        out_mm = (out_sec % 3600) // 60
        out_ss = out_sec % 60
        tc_out = f"{out_hh:02d}:{out_mm:02d}:{out_ss:02d}:{out_rem:02d}"
        
        lines.append(f"{idx:03d}  001      V     C        00:00:00:00 00:00:00:01 {tc_in} {tc_out}")
        lines.append(f"* FROM CLIP NAME: Marker")
        marker_text = f"{name} | {note}" if note else name
        lines.append(f"|C:ResolveColor{color} |M:{marker_text} |D:{dur}")
        lines.append("")
        
    with open(output_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return output_filepath

def generate_fcpxml_timeline(manifest, output_filepath, aspect="9:16", include_overlays=True, text_mode="image"):
    """
    Generates a standard Final Cut Pro XML (FCPXML 1.10) file 100% compatible with
    DaVinci Resolve Studio for 1-click timeline import via File > Import > Timeline.
    Embeds calibrated kinetic PNG overlays directly on Track V2 or native editable text titles.
    """
    fps = manifest.get("fps", 60.0)
    int_fps = int(round(fps)) if round(fps) > 0 else 60
    
    # Pick timeline config matching aspect
    timeline_cfg = next((t for t in manifest.get("timelines", []) if t.get("aspect_ratio") == aspect), None)
    if not timeline_cfg and manifest.get("timelines"):
        timeline_cfg = manifest["timelines"][0]
        
    width = timeline_cfg.get("width", 720 if aspect == "9:16" else 1280)
    height = timeline_cfg.get("height", 1280 if aspect == "9:16" else 720)
    timeline_name = timeline_cfg.get("name", "AI_Cinematic_Reel")
    
    # Build XML Root
    fcpxml = ET.Element("fcpxml", version="1.10")
    
    # 1. Resources Section
    resources = ET.SubElement(fcpxml, "resources")
    
    # Primary timeline format
    ET.SubElement(
        resources, "format",
        id="r_format",
        name=f"FFVideoFormat{width}x{height}p{int_fps}",
        frameDuration=f"1/{int_fps}s",
        width=str(width),
        height=str(height)
    )
    
    # Effect resource for native editable titles
    if include_overlays and text_mode == "native_title":
        ET.SubElement(
            resources, "effect",
            id="r_title_effect",
            name="Basic Title",
            uid="Basic Title"
        )
    
    # Asset resources for Raw Clips (with duration and native format)
    asset_id_map = {}
    format_ids = set(["r_format"])
    res_counter = 1
    
    unique_raw_clips = []
    for cp in manifest.get("raw_footage_paths", []):
        if cp not in unique_raw_clips:
            unique_raw_clips.append(cp)

    for clip_path in unique_raw_clips:
        res_id = f"r_asset_{res_counter}"
        res_counter += 1
        asset_id_map[clip_path] = res_id
        
        meta = get_clip_metadata(clip_path) if get_clip_metadata else None
        dur_sec = meta.get("duration", 10.0) if meta else 10.0
        clip_fps = int(round(meta.get("fps", int_fps))) if meta else int_fps
        w = meta.get("width", width) if meta else width
        h = meta.get("height", height) if meta else height
        clip_frames = int(round(dur_sec * clip_fps))
        
        fmt_id = f"r_fmt_{w}x{h}p{clip_fps}"
        if fmt_id not in format_ids:
            ET.SubElement(
                resources, "format",
                id=fmt_id,
                name=f"FFVideoFormat{w}x{h}p{clip_fps}",
                frameDuration=f"1/{clip_fps}s",
                width=str(w),
                height=str(h)
            )
            format_ids.add(fmt_id)
            
        audio_mode = timeline_cfg.get("audio_mode", "vo")
        # Check if this clip has audio to preserve on Track A2 (Type 2 Diegetic Foley, Type 3 Candid Banter, or camera audio modes)
        has_cam_audio = "1" if (audio_mode in ("preview", "cam_audio", "hybrid") or any(
            (os.path.basename(seg.get("clip_path", "")) == os.path.basename(clip_path) or seg.get("clip_filename") == os.path.basename(clip_path)) and 
            (seg.get("audio_action") in ("spotlight_lcut", "foley_texture") or seg.get("audio_category") in ("candid_reaction", "diegetic_foley") or seg.get("is_l_cut_candidate"))
            for seg in timeline_cfg.get("segments", [])
        )) else "0"

        ET.SubElement(
            resources, "asset",
            id=res_id,
            name=os.path.basename(clip_path),
            src=to_fcpxml_url(clip_path),
            format=fmt_id,
            duration=format_fcpxml_time(clip_frames, clip_fps),
            start="0s",
            hasVideo="1",
            hasAudio=has_cam_audio
        )
        
    # Asset resources for PNG Overlays (only if image text_mode)
    if include_overlays and text_mode == "image":
        for ov in timeline_cfg.get("overlays", []):
            ov_path = ov.get("filepath")
            if ov_path and ov_path not in asset_id_map:
                res_id = f"r_asset_{res_counter}"
                res_counter += 1
                asset_id_map[ov_path] = res_id
                
                ET.SubElement(
                    resources, "asset",
                    id=res_id,
                    name=os.path.basename(ov_path),
                    src=to_fcpxml_url(ov_path),
                    start="0s",
                    hasVideo="1"
                )

    # Asset resources for Music Track (Track A2) and Voiceover (Track A1)
    music_p = timeline_cfg.get("music_path")
    if music_p and os.path.exists(music_p) and music_p not in asset_id_map:
        res_id = f"r_asset_{res_counter}"
        res_counter += 1
        asset_id_map[music_p] = res_id
        ET.SubElement(
            resources, "asset",
            id=res_id,
            name=os.path.basename(music_p),
            src=to_fcpxml_url(music_p),
            start="0s",
            hasAudio="1"
        )

    vo_p = timeline_cfg.get("vo_path")
    if vo_p and os.path.exists(vo_p) and vo_p not in asset_id_map:
        res_id = f"r_asset_{res_counter}"
        res_counter += 1
        asset_id_map[vo_p] = res_id
        ET.SubElement(
            resources, "asset",
            id=res_id,
            name=os.path.basename(vo_p),
            src=to_fcpxml_url(vo_p),
            start="0s",
            hasAudio="1"
        )

    # 2. Library & Sequence
    library = ET.SubElement(fcpxml, "library")
    event = ET.SubElement(library, "event", name="AI_Director_Edits")
    project = ET.SubElement(event, "project", name=timeline_name)
    
    total_frames = timeline_cfg.get("total_frames", 1800)
    sequence = ET.SubElement(
        project, "sequence",
        format="r_format",
        duration=format_fcpxml_time(total_frames, int_fps),
        tcStart="0s"
    )
    spine = ET.SubElement(sequence, "spine")
    
    # 3. Add Video Clips to Spine (Track V1)
    accumulated_offset = 0
    
    for idx, seg in enumerate(timeline_cfg.get("segments", [])):
        clip_path = seg.get("clip_path") or seg.get("clip_filename")
        # Match asset ID
        asset_id = None
        for p, a_id in asset_id_map.items():
            if os.path.basename(p) == os.path.basename(clip_path):
                asset_id = a_id
                break
                
        if not asset_id:
            continue
            
        dur_frames = seg.get("duration_frames", int_fps * 5)
        media_fps = seg.get("media_fps", int_fps)
        src_start = seg.get("src_start_frame", seg.get("start_frame", 0))
        start_time_str = format_fcpxml_time(src_start, media_fps)
        
        clip_elem = ET.SubElement(
            spine, "asset-clip",
            ref=asset_id,
            name=os.path.basename(clip_path),
            offset=format_fcpxml_time(accumulated_offset, int_fps),
            start=start_time_str,
            duration=format_fcpxml_time(dur_frames, int_fps),
            format="r_format"
        )

        # 4-Track (Solo) / 6-Track (Dual) Sound Hierarchy on Timeline:
        # Track A1 (lane="-1"): Scratch_Audio_Muted (camera scratch audio / Tri-Vector L-Cut)
        # Track A2 (lane="-2"): Background_Music (ducked to -18dB under speech)
        # Track A3 (lane="-3"): SFX_Crunch / Foley cues
        # Track A4 (lane="-4"): Master_Dialogue_VO (solo) or VO_Divya (dual)
        # Track A5 (lane="-5"): VO_Adarsha (dual, when dual VO stems provided)
        # Track A6 (lane="-6"): VO_Master_Ref (dual safety reference, muted)
        if idx == 0:
            music_p = timeline_cfg.get("music_path")
            if music_p and os.path.exists(music_p):
                music_aid = asset_id_map.get(music_p)
                if music_aid:
                    bgm_elem = ET.SubElement(
                        clip_elem, "asset-clip",
                        lane="-2",
                        ref=music_aid,
                        name=f"Background_Music: {os.path.basename(music_p)}",
                        offset=start_time_str,
                        start="0s",
                        duration=format_fcpxml_time(total_frames, int_fps),
                        audioRole="music"
                    )
                    if timeline_cfg.get("vo_path") or timeline_cfg.get("vo_divya_path"):
                        ET.SubElement(bgm_elem, "adjust-volume", amount="-18dB")

            vo_divya_p = timeline_cfg.get("vo_divya_path")
            vo_adarsha_p = timeline_cfg.get("vo_adarsha_path")
            vo_p = timeline_cfg.get("vo_path")
            if vo_divya_p and os.path.exists(vo_divya_p) and vo_divya_p in asset_id_map:
                ET.SubElement(
                    clip_elem, "asset-clip",
                    lane="-4",
                    ref=asset_id_map[vo_divya_p],
                    name=f"VO_Divya: {os.path.basename(vo_divya_p)}",
                    offset=start_time_str,
                    start="0s",
                    duration=format_fcpxml_time(total_frames, int_fps),
                    audioRole="dialogue"
                )
            elif vo_p and os.path.exists(vo_p) and vo_p in asset_id_map:
                ET.SubElement(
                    clip_elem, "asset-clip",
                    lane="-4",
                    ref=asset_id_map[vo_p],
                    name=f"Master_Dialogue_VO: {os.path.basename(vo_p)}",
                    offset=start_time_str,
                    start="0s",
                    duration=format_fcpxml_time(total_frames, int_fps),
                    audioRole="dialogue"
                )
            if vo_adarsha_p and os.path.exists(vo_adarsha_p) and vo_adarsha_p in asset_id_map:
                ET.SubElement(
                    clip_elem, "asset-clip",
                    lane="-5",
                    ref=asset_id_map[vo_adarsha_p],
                    name=f"VO_Adarsha: {os.path.basename(vo_adarsha_p)}",
                    offset=start_time_str,
                    start="0s",
                    duration=format_fcpxml_time(total_frames, int_fps),
                    audioRole="dialogue"
                )
            if (vo_divya_p or vo_adarsha_p) and vo_p and os.path.exists(vo_p) and vo_p in asset_id_map:
                ref_elem = ET.SubElement(
                    clip_elem, "asset-clip",
                    lane="-6",
                    ref=asset_id_map[vo_p],
                    name=f"VO_Master_Ref: {os.path.basename(vo_p)}",
                    offset=start_time_str,
                    start="0s",
                    duration=format_fcpxml_time(total_frames, int_fps),
                    audioRole="dialogue"
                )
                ET.SubElement(ref_elem, "adjust-volume", amount="-96dB")

        # Track A1 (lane="-1"): Scratch_Audio_Muted & Tri-Vector Camera Audio Alignment
        # - Type 3 (Candid Banter / L-Cut): Attach at 0dB (unscripted chemistry featured, studio VO pauses)
        # - Type 2 (Diegetic Foley): Attach at -15dB (atmospheric location realism under VO)
        # - Type 1 (Production Noise): Muted (zero audio attached or volume muted)
        seg_action = seg.get("audio_action") or seg.get("acoustic_vector", {}).get("audio_action")
        seg_cat = seg.get("audio_category") or seg.get("acoustic_vector", {}).get("broll_audio_category")
        is_lcut_seg = seg.get("is_l_cut_candidate") or seg.get("acoustic_vector", {}).get("is_l_cut_candidate", False) or (seg_action == "spotlight_lcut")

        if is_lcut_seg or seg_cat == "candid_reaction":
            # Type 3: Spotlight L-Cut at 0dB on Track A1
            live_a = ET.SubElement(
                clip_elem, "asset-clip",
                lane="-1",
                ref=asset_id,
                name=f"Live Banter: {os.path.basename(clip_path)}",
                offset=start_time_str,
                start=start_time_str,
                duration=format_fcpxml_time(dur_frames, int_fps),
                audioRole="dialogue"
            )
            ET.SubElement(live_a, "adjust-volume", amount="0dB")
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="🎙️ CANDID BANTER (L-Cut)",
                note="Feature live camera dialogue (0dB) on Track A1. Studio Voiceover paused."
            )
        elif seg_action == "foley_texture" or seg_cat == "diegetic_foley":
            # Type 2: Diegetic Foley dipped to -15dB on Track A1
            live_a = ET.SubElement(
                clip_elem, "asset-clip",
                lane="-1",
                ref=asset_id,
                name=f"Foley: {os.path.basename(clip_path)}",
                offset=start_time_str,
                start=start_time_str,
                duration=format_fcpxml_time(dur_frames, int_fps),
                audioRole="effects"
            )
            ET.SubElement(live_a, "adjust-volume", amount="-15dB")
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="🍃 DIEGETIC FOLEY (-15dB)",
                note="Keep Track A1 at -15dB under Voiceover as environmental atmospheric texture."
            )
        elif seg_action == "mute" or seg_cat == "production_noise":
            # Type 1: Production Noise (Marked to verify muted status)
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="🔇 MUTE CAMERA MIC",
                note="Production noise / camera handling chatter. Track A1 Scratch_Audio_Muted."
            )
        elif audio_mode in ("preview", "cam_audio", "hybrid"):
            # Preview mode attaches standard camera audio on Track A1
            ET.SubElement(
                clip_elem, "asset-clip",
                lane="-1",
                ref=asset_id,
                name=f"Cam Audio: {os.path.basename(clip_path)}",
                offset=start_time_str,
                start=start_time_str,
                duration=format_fcpxml_time(dur_frames, int_fps),
                audioRole="effects"
            )
        
        # Add Transform if present (or auto-inject 1.18x Punch Cut on Pattern Interrupts)
        transform = seg.get("transform")
        role_str = str(seg.get("role", "")).lower()
        if not transform and (seg.get("is_pattern_interrupt") or "interrupt" in role_str or "pattern" in role_str):
            transform = {"scale": "1.18 1.18", "position": "0 0"}
            
        if transform:
            pos = transform.get("position", "0 0")
            anchor = transform.get("anchor", "0 0")
            scale = transform.get("scale", "1 1")
            ET.SubElement(clip_elem, "adjust-transform", position=pos, anchor=anchor, scale=scale)
        
        # Add Voiceover Marker if defined for this cut (skip if this cut is a live candid banter spotlight)
        vo_line = seg.get("voiceover_line")
        if vo_line and "[LIVE CANDID BANTER" not in vo_line:
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value=f"VO: {vo_line[:30]}...",
                note=f"Spoken Voiceover: \"{vo_line}\""
            )
            
        # Add Pattern Interrupt / Loop / Climax Markers directly to clip element
        if seg.get("is_pattern_interrupt") or "interrupt" in role_str or "pattern" in role_str:
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="PATTERN INTERRUPT (1.18x Punch)",
                note="Attention-reset beat: Scale punch & sound riser to stop 14s AVD cliff"
            )
        elif "loop" in role_str:
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="SEAMLESS LOOP ANCHOR",
                note="Connects directly into Opening Hook for >100% APV loop"
            )
        elif "climax" in role_str or "darshan" in role_str:
            ET.SubElement(
                clip_elem, "marker",
                start=start_time_str,
                duration=f"1/{int_fps}s",
                value="HERO CLIMAX / DARSHAN",
                note="Front-loaded emotional climax before viewer drop-off"
            )

        # Add custom timeline markers falling within this cut
        cut_tl_start = accumulated_offset
        cut_tl_end = accumulated_offset + dur_frames
        for m in timeline_cfg.get("markers", []):
            mf = int(m.get("frame", 0))
            if cut_tl_start <= mf < cut_tl_end:
                m_name = m.get("name", "Marker")
                if not any(k in m_name.lower() for k in ("vo cue", "cut point", "peak highlight", "overlay:", "⚡ pattern interrupt", "🔁 seamless loop", "👑 hero climax")):
                    rel_f = mf - cut_tl_start
                    m_media_frame = src_start + int(round(rel_f * (media_fps / int_fps)))
                    m_start_str = format_fcpxml_time(m_media_frame, media_fps)
                    m_note = m.get("note", "")
                    ET.SubElement(
                        clip_elem, "marker",
                        start=m_start_str,
                        duration=f"1/{int_fps}s",
                        value=m_name,
                        note=m_note or m_name
                    )
            
        # Attach native editable Title or image overlay on Lane 1 (Track V2)
        # Child offset formula: Parent Start + (Overlay Start - Cut Start in parent frames)
        if include_overlays:
            cut_start_sec = accumulated_offset / int_fps
            cut_end_sec = (accumulated_offset + dur_frames) / int_fps

            matching_overlays = []
            for o in timeline_cfg.get("overlays", []):
                ov_start_sec = o.get("record_sec", o.get("start_sec", (o.get("record_frame", 0) / int_fps)))
                if (cut_start_sec - 0.05) <= ov_start_sec < (cut_end_sec - 0.05):
                    matching_overlays.append(o)

            for matching_ov in matching_overlays:
                ov_dur = matching_ov.get("duration_frames", dur_frames)
                ov_start_sec = matching_ov.get("record_sec", matching_ov.get("start_sec", (matching_ov.get("record_frame", 0) / int_fps)))
                delta_sec = max(0.0, ov_start_sec - cut_start_sec)
                # Clamp overlay duration so it never extends past cut boundary
                max_ov_dur_sec = max(0.4, cut_end_sec - (cut_start_sec + delta_sec))
                ov_dur = min(ov_dur, int(round(max_ov_dur_sec * int_fps)))
                delta_media_frames = int(round(delta_sec * media_fps))
                child_start_frame = src_start + delta_media_frames
                child_offset_str = format_fcpxml_time(child_start_frame, media_fps)

                headline = matching_ov.get("headline", seg.get("role", "Title"))
                subline = matching_ov.get("subline", "")
                tag = matching_ov.get("tag", "")
                display_text = f"{headline}\n{subline}" if subline else headline
                if tag:
                    display_text = f"{tag}\n{display_text}"

                if text_mode == "image":
                    ov_path = matching_ov.get("filepath")
                    ov_asset_id = asset_id_map.get(ov_path)
                    if ov_asset_id:
                        ov_clip_el = ET.SubElement(
                            clip_elem, "asset-clip",
                            lane="1",
                            ref=ov_asset_id,
                            name=matching_ov.get("filename", os.path.basename(ov_path)),
                            offset=child_offset_str,
                            start="0s",
                            duration=format_fcpxml_time(ov_dur, int_fps)
                        )
                        # Add dynamic subtle Ken Burns zoom / float so title card gently animates
                        ET.SubElement(
                            ov_clip_el, "adjust-transform",
                            position="0 0",
                            scale="1.02 1.02"
                        )
                elif text_mode == "native_title":
                    title_elem = ET.SubElement(
                        clip_elem, "title",
                        ref="r_title_effect",
                        name=headline,
                        lane="1",
                        offset=child_offset_str,
                        duration=format_fcpxml_time(ov_dur, int_fps),
                        start="0s"
                    )
                    ET.SubElement(
                        title_elem, "param",
                        name="Position",
                        key="9999/999166631/1/100/101",
                        value="0 -0.6"
                    )
                    txt_node = ET.SubElement(title_elem, "text")
                    t_style = ET.SubElement(txt_node, "text-style", ref=f"ts_{matching_ov.get('sequence', idx+1)}")
                    t_style.text = display_text
                    ts_def = ET.SubElement(title_elem, "text-style-def", id=f"ts_{matching_ov.get('sequence', idx+1)}")
                    ET.SubElement(
                        ts_def, "text-style",
                        font="Segoe UI",
                        fontSize="48",
                        fontColor="1 1 1 1",
                        bold="1",
                        alignment="center"
                    )

        accumulated_offset += dur_frames

    # Format pretty XML
    xml_str = ET.tostring(fcpxml, encoding="utf-8")
    parsed = minidom.parseString(xml_str)
    pretty_xml = parsed.toprettyxml(indent="  ", encoding="utf-8")
    
    with open(output_filepath, "wb") as f:
        f.write(pretty_xml)
        
    return output_filepath

def generate_remotion_spec(timeline_cfg, output_filepath, target_fps=60.0, width=1080, height=1920):
    """
    Generates a deterministic Remotion Composition JSON specification (remotion_timeline.json).
    Enables zero-friction programmatic video rendering in Remotion / React:
    - Exact frame numbers (start, duration, inFrame, outFrame)
    - Video track clips
    - Overlay assets
    - Audio stems (music, VO)
    """
    int_fps = int(round(target_fps)) if round(target_fps) > 0 else 60
    segments = timeline_cfg.get("segments", [])
    overlays = timeline_cfg.get("overlays", [])
    music_file = timeline_cfg.get("music_path") or timeline_cfg.get("music_file")
    
    total_duration_frames = sum(s.get("duration_frames", int(round(s.get("duration_sec", 2.0) * int_fps))) for s in segments)
    
    video_track = []
    acc_frames = 0
    for idx, seg in enumerate(segments):
        clip_path = seg.get("clip_path") or seg.get("filename", "")
        dur_f = seg.get("duration_frames", int(round(seg.get("duration_sec", 2.0) * int_fps)))
        in_sec = float(seg.get("start_sec", 0.0))
        in_f = int(round(in_sec * int_fps))
        out_f = in_f + dur_f
        
        video_track.append({
            "index": idx,
            "filename": os.path.basename(clip_path),
            "src": clip_path,
            "from": acc_frames,
            "durationInFrames": dur_f,
            "inFrame": in_f,
            "outFrame": out_f,
            "role": seg.get("role", f"Cut {idx+1}")
        })
        acc_frames += dur_f
        
    overlay_track = []
    for o_idx, ov in enumerate(overlays):
        ov_path = ov.get("filepath") or ov.get("path", "")
        rec_f = ov.get("record_frame", 0)
        dur_f = ov.get("duration_frames", int_fps * 2)
        overlay_track.append({
            "index": o_idx,
            "filename": os.path.basename(ov_path),
            "src": ov_path,
            "from": rec_f,
            "durationInFrames": dur_f,
            "headline": ov.get("headline", ""),
            "subline": ov.get("subline", "")
        })
        
    audio_tracks = []
    # Track A1: Voiceover Spine
    vo_file = timeline_cfg.get("vo_path")
    if vo_file and os.path.exists(vo_file):
        audio_tracks.append({
            "track": 1,
            "name": "Track A1: Voiceover Spine",
            "type": "voiceover",
            "filename": os.path.basename(vo_file),
            "src": os.path.abspath(vo_file),
            "from": 0,
            "durationInFrames": total_duration_frames,
            "volume": 1.0
        })

    # Track A2: Ambient Foley & Live Reaction (B-Roll Speech Alignment)
    camera_audio_clips = []
    c_acc_frames = 0
    for idx, seg in enumerate(segments):
        clip_path = seg.get("clip_path") or seg.get("filename", "")
        dur_f = seg.get("duration_frames", int(round(seg.get("duration_sec", 2.0) * int_fps)))
        in_sec = float(seg.get("start_sec", 0.0))
        in_f = int(round(in_sec * int_fps))
        out_f = in_f + dur_f
        
        seg_action = seg.get("audio_action") or seg.get("acoustic_vector", {}).get("audio_action", "ambient")
        seg_cat = seg.get("audio_category") or seg.get("acoustic_vector", {}).get("broll_audio_category", "pure_ambient")
        is_lcut = seg.get("is_l_cut_candidate") or (seg_action == "spotlight_lcut")
        
        vol = 0.0
        if is_lcut or seg_cat == "candid_reaction":
            vol = 1.0  # 0dB dialogue spotlight
        elif seg_action == "foley_texture" or seg_cat == "diegetic_foley":
            vol = 0.18 # -15dB environmental foley
        elif timeline_cfg.get("audio_mode") in ("preview", "cam_audio", "hybrid"):
            vol = 0.80
            
        camera_audio_clips.append({
            "index": idx,
            "filename": os.path.basename(clip_path),
            "src": clip_path,
            "from": c_acc_frames,
            "durationInFrames": dur_f,
            "inFrame": in_f,
            "outFrame": out_f,
            "category": seg_cat,
            "action": seg_action,
            "volume": vol
        })
        c_acc_frames += dur_f
        
    audio_tracks.append({
        "track": 2,
        "name": "Track A2: Ambient Foley & Live Reaction",
        "type": "camera_live_audio",
        "items": camera_audio_clips
    })

    # Track A3: Background Music Bed
    if music_file and os.path.exists(music_file):
        audio_tracks.append({
            "track": 3,
            "name": "Track A3: Music Bed",
            "type": "music_bed",
            "filename": os.path.basename(music_file),
            "src": os.path.abspath(music_file),
            "from": 0,
            "durationInFrames": total_duration_frames,
            "volume": 0.20 if vo_file else 0.85
        })
        
    spec = {
        "version": "1.0.0",
        "format": "remotion-composition",
        "fps": int_fps,
        "width": width,
        "height": height,
        "durationInFrames": total_duration_frames,
        "durationSec": round(total_duration_frames / int_fps, 2),
        "tracks": {
            "video": video_track,
            "overlays": overlay_track,
            "audio": audio_tracks
        }
    }
    
    with open(output_filepath, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)
        
    return output_filepath


# Note: DaVinci Resolve Master Timeline assembly is handled via native FCPXML 1.10
# (generate_fcpxml_timeline), and live sync is handled via Alt+A / Alt+R hotkeys.

def build_resolve_package(
    footage_files=None,
    segments=None,
    overlays=None,
    script_data=None,
    color_profiles=None,
    output_dir=None,
    project_title="AI_Cinematic_Reel",
    target_fps=60.0,
    aspect="9:16",
    timeline_res="720p",
    **kwargs
):
    """
    Compiles the complete DaVinci Resolve Studio package inside the project archive:
    - project_timeline.fcpxml (FCPXML 1.10 Master Timeline)
    - project_markers.edl (CMX 3600 marker cues)
    - remotion_timeline.json (Deterministic Remotion Composition Spec)
    - Synchronized via Alt+A (Forward Sync) and Alt+R (Reverse Sync)
    """
    footage_files = footage_files or []
    segments = segments or []
    overlays = overlays or []
    script_data = script_data or {}
    color_profiles = color_profiles or {}
    output_dir = output_dir or "."

    os.makedirs(output_dir, exist_ok=True)
    deliveries_dir = os.path.join(output_dir, "Deliveries")
    os.makedirs(deliveries_dir, exist_ok=True)
    manifest_path = os.path.join(output_dir, "resolve_manifest.json")
    fcpxml_path = os.path.join(output_dir, "project_timeline.fcpxml")
    edl_path = os.path.join(output_dir, "project_markers.edl")
    
    
    # Calculate markers
    markers = []
    accumulated_frames = 0
    
    for seg in script_data.get("segments", []):
        rec_frame = seg["record_frame"]
        dur_frames = seg["duration_frames"]
        rec_sec = float(seg.get("start_sec", 0.0))
        
        # 1. Voiceover vs Candid Banter Marker
        seg_action = seg.get("audio_action") or seg.get("acoustic_vector", {}).get("audio_action")
        seg_cat = seg.get("audio_category") or seg.get("acoustic_vector", {}).get("broll_audio_category")
        is_lcut_seg = seg.get("is_l_cut_candidate") or seg.get("acoustic_vector", {}).get("is_l_cut_candidate", False) or (seg_action == "spotlight_lcut")
        vo_text = seg.get("suggested_voiceover", "")

        if is_lcut_seg or seg_cat == "candid_reaction" or "[LIVE CANDID BANTER" in vo_text:
            # Yellow Marker: Candid Banter / L-Cut
            markers.append({
                "frame": rec_frame,
                "time_sec": round(rec_frame / target_fps, 3),
                "color": "Yellow",
                "name": f"🎙️ Candid Banter (L-Cut) #{seg.get('sequence', 1)}",
                "note": "Feature live camera audio at 0dB on Track A2. Studio Voiceover paused.",
                "duration": dur_frames,
                "customData": "LIVE_CANDID_BANTER"
            })
        else:
            # 1. Cyan Marker: Voiceover Narration Cue
            markers.append({
                "frame": rec_frame,
                "time_sec": round(rec_frame / target_fps, 3),
                "color": "Cyan",
                "name": f"VO Cue #{seg.get('sequence', 1)}: {seg.get('role', 'Scene')}",
                "note": f"Tone: {seg.get('vocal_tone', 'Warm')}\n\"{vo_text}\"",
                "duration": 1,
                "customData": vo_text
            })
            
        if seg_action == "foley_texture" or seg_cat == "diegetic_foley":
            markers.append({
                "frame": rec_frame + 2,
                "time_sec": round((rec_frame + 2) / target_fps, 3),
                "color": "Green",
                "name": f"🍃 Diegetic Foley (-15dB) #{seg.get('sequence', 1)}",
                "note": "Keep Track A2 at -15dB under Voiceover as environmental atmospheric texture.",
                "duration": 1
            })
        elif seg_action == "mute" or seg_cat == "production_noise":
            markers.append({
                "frame": rec_frame + 2,
                "time_sec": round((rec_frame + 2) / target_fps, 3),
                "color": "White",
                "name": f"🔇 Mute Camera Mic #{seg.get('sequence', 1)}",
                "note": "Production noise / camera handling chatter. Track A2 muted.",
                "duration": 1
            })
        
        # 1b. Orange Marker: Pattern Interrupt (Scale Punch & Sound Riser)
        role_str = str(seg.get('role', '')).lower()
        if seg.get("is_pattern_interrupt") or "interrupt" in role_str or "pattern" in role_str:
            markers.append({
                "frame": rec_frame,
                "time_sec": round(rec_frame / target_fps, 3),
                "color": "Orange",
                "name": "⚡ Pattern Interrupt (1.18x Punch)",
                "note": "Attention-reset beat: Scale punch & sound riser to stop 14s AVD cliff",
                "duration": dur_frames
            })
        elif "loop" in role_str:
            markers.append({
                "frame": rec_frame,
                "time_sec": round(rec_frame / target_fps, 3),
                "color": "Purple",
                "name": "🔁 Seamless Loop Anchor",
                "note": "Connects directly into Opening Hook for >100% APV loop",
                "duration": dur_frames
            })
        elif "climax" in role_str or "darshan" in role_str:
            markers.append({
                "frame": rec_frame,
                "time_sec": round(rec_frame / target_fps, 3),
                "color": "Blue",
                "name": "👑 Hero Climax / Darshan",
                "note": "Front-loaded emotional & visual peak",
                "duration": dur_frames
            })
        
        # 2. Green Marker: Aesthetic Highlight Peak
        sc_val = seg.get("aesthetic_score") if seg.get("aesthetic_score") is not None else 85.0
        if sc_val >= 85.0:
            markers.append({
                "frame": rec_frame + int(dur_frames * 0.3),
                "time_sec": round((rec_frame + int(dur_frames * 0.3)) / target_fps, 3),
                "color": "Green",
                "name": f"Peak Highlight ({sc_val:.1f} ★)",
                "note": seg.get("visual_description", ""),
                "duration": 1
            })
            
        # 3. Cut Point Marker: Cyan for Transitions (J-Cut/Whip/Dissolve), Yellow for Standard Beat Cuts
        trans = seg.get("transition") or seg.get("transition_out")
        if trans:
            if isinstance(trans, dict):
                trans_type = trans.get("type", "cut").replace('_', ' ').title()
                trans_note = trans.get("instruction") or f"Directorial Transition: {trans_type}"
                if trans.get("sfx_cue"):
                    trans_note += f" | SFX Cue: {trans['sfx_cue']}"
            else:
                trans_type = str(trans).replace('_', ' ').title()
                trans_note = f"Directorial Transition: {trans_type}"

            markers.append({
                "frame": rec_frame + dur_frames - 1,
                "time_sec": round((rec_frame + dur_frames - 1) / target_fps, 3),
                "color": "Cyan",
                "name": f"⚡ TRANSITION: {trans_type.upper()}",
                "note": trans_note,
                "duration": 1
            })
        else:
            markers.append({
                "frame": rec_frame + dur_frames - 1,
                "time_sec": round((rec_frame + dur_frames - 1) / target_fps, 3),
                "color": "Yellow",
                "name": f"Cut Point #{seg['sequence']}",
                "note": "Standard visual beat cut",
                "duration": 1
            })
        
    # 4. Fuchsia Markers: Mobile Overlay In-Points
    for ov in overlays:
        markers.append({
            "frame": ov["record_frame"],
            "time_sec": ov.get("record_sec", round(ov["record_frame"] / target_fps, 3)),
            "color": "Fuchsia",
            "name": f"Overlay: {ov['tag']}",
            "note": f"{ov['headline']} - {ov['subline']}",
            "duration": ov["duration_frames"]
        })

    # 5. Custom Timeline Markers (from kwargs or plan)
    custom_markers = kwargs.get("custom_markers") or kwargs.get("markers") or []
    if not custom_markers and script_data.get("custom_markers"):
        custom_markers = script_data.get("custom_markers", [])
    for cm in custom_markers:
        f = int(cm.get("frame", 0))
        markers.append({
            "frame": f,
            "time_sec": cm.get("time_sec", round(f / target_fps, 3)),
            "color": cm.get("color", "Cyan"),
            "name": cm.get("name", "Marker"),
            "note": cm.get("note", ""),
            "duration": int(cm.get("duration", 1))
        })

    # Prepare timeline configurations with frame rate conforming
    timeline_segments = []
    for s in script_data.get("segments", []):
        clip_p = s.get("clip_path") or ""
        if not os.path.exists(clip_p):
            for raw_p in footage_files:
                if os.path.basename(raw_p) == os.path.basename(clip_p):
                    clip_p = raw_p
                    break
        meta = get_clip_metadata(clip_p) if (get_clip_metadata and os.path.exists(clip_p)) else None
        media_fps = float(meta.get("fps", target_fps)) if meta else float(target_fps)
        
        tl_dur_sec = float(s.get("duration_sec", 2.0))
        start_sec = float(s.get("start_sec", 0.0))
        end_sec = float(s.get("end_sec", start_sec + tl_dur_sec))
        
        # Source media native frame coordinates (conformed to media_fps)
        src_in_frame = sec_to_frame_number(start_sec, media_fps)
        src_dur_frames = sec_to_frame_number(tl_dur_sec, media_fps)
        src_end_frame = src_in_frame + src_dur_frames
        
        # Timeline frame coordinates (conformed to target_fps)
        tl_dur_frames = sec_to_frame_number(tl_dur_sec, target_fps)
        
        timeline_segments.append({
            "sequence": s["sequence"],
            "clip_filename": s["filename"],
            "clip_path": clip_p,
            "media_fps": media_fps,
            "src_start_frame": src_in_frame,
            "src_end_frame": src_end_frame,
            "src_duration_frames": src_dur_frames,
            "start_frame": sec_to_frame_number(start_sec, target_fps),
            "end_frame": sec_to_frame_number(end_sec, target_fps),
            "start_sec": start_sec,
            "duration_sec": tl_dur_sec,
            "end_sec": end_sec,
            "record_frame": s["record_frame"],
            "duration_frames": tl_dur_frames,
            "start_timecode": sec_to_smpte_timecode(start_sec, target_fps),
            "end_timecode": sec_to_smpte_timecode(end_sec, target_fps),
            "voiceover_line": s.get("suggested_voiceover", ""),
            "scene_description": s.get("visual_description", ""),
            "role": s.get("role", ""),
            "is_pattern_interrupt": s.get("is_pattern_interrupt", False),
            "audio_action": s.get("audio_action", s.get("acoustic_vector", {}).get("audio_action", "ambient")),
            "audio_category": s.get("audio_category", s.get("acoustic_vector", {}).get("broll_audio_category", "pure_ambient")),
            "is_l_cut_candidate": s.get("is_l_cut_candidate", s.get("acoustic_vector", {}).get("is_l_cut_candidate", False))
        })
        if s.get("transform"):
            timeline_segments[-1]["transform"] = s["transform"]
        
    total_frames = script_data.get("total_frames", 1800)

    # Lightweight proxy timeline for maximum smoothness and real-time playback
    # (DaVinci Resolve scales directly from raw 4K camera sources on Deliver page export)
    is_vertical = (aspect == "9:16")
    if timeline_res == "480p":
        tl_width = 480 if is_vertical else 854
        tl_height = 854 if is_vertical else 480
    elif timeline_res == "1080p":
        tl_width = 1080 if is_vertical else 1920
        tl_height = 1920 if is_vertical else 1080
    else:
        tl_width = 720 if is_vertical else 1280
        tl_height = 1280 if is_vertical else 720
    tl_name = f"{project_title}_Vertical_9x16" if is_vertical else f"{project_title}_Horizontal_16x9"

    timelines = [
        {
            "name": tl_name,
            "aspect_ratio": aspect,
            "width": tl_width,
            "height": tl_height,
            "fps": target_fps,
            "total_frames": total_frames,
            "render_format": "mp4",
            "render_codec": "H264",
            "segments": timeline_segments,
            "overlays": overlays,
            "markers": markers,
            "music_path": kwargs.get("music_path"),
            "vo_path": kwargs.get("vo_path"),
            "audio_mode": kwargs.get("audio_mode", "vo"),
            "channel": kwargs.get("channel", "disha")
        }
    ]

    overlay_movs = [os.path.abspath(o["mov_filepath"]) for o in overlays if o.get("mov_filepath") and os.path.exists(o["mov_filepath"])]
    overlay_pngs = [os.path.abspath(o["filepath"]) for o in overlays if o.get("filepath") and os.path.exists(o["filepath"])]

    manifest = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "project_name": project_title,
        "fps": target_fps,
        "total_duration_sec": script_data.get("total_duration_sec", 60.0),
        "source_directory": os.path.dirname(footage_files[0]) if footage_files else "",
        "output_render_dir": deliveries_dir,
        "raw_footage_paths": list(dict.fromkeys(os.path.abspath(f) for f in footage_files)),
        "overlay_png_paths": overlay_pngs,
        "overlay_mov_paths": overlay_movs,
        "color_profiles": color_profiles,
        "timelines": timelines
    }

    # Generate Master FCPXML with Calibrated Kinetic PNG Overlays on Track V2
    generate_fcpxml_timeline(manifest, fcpxml_path, aspect=aspect, include_overlays=True, text_mode="image")
    
    # Generate voiceover-only sidecar SRT & kinetic ASS captions directly inside Deliveries/
    # matching the exact timeline name so exported videos (<Timeline_Name>.mp4) auto-pair
    if timelines:
        deliveries_srt_path = os.path.join(deliveries_dir, f"{tl_name}.srt")
        generate_srt_subtitles(timelines[0], deliveries_srt_path, fps=target_fps)
        try:
            from .kinetic_captions import generate_kinetic_ass_captions
            from .transcriber import load_transcript_words
            stt_words, stt_path = load_transcript_words(output_dir)
            deliveries_ass_path = os.path.join(deliveries_dir, f"{tl_name}_kinetic.ass")
            generate_kinetic_ass_captions(
                timelines[0],
                deliveries_ass_path,
                fps=target_fps,
                overlay_preset=kwargs.get("overlay_preset", "everyday_gold"),
                width=tl_width,
                height=tl_height,
                word_timestamps=stt_words or None,
            )
            if stt_words:
                print(f"[INFO] Kinetic ASS captions synced to STT word timestamps ({len(stt_words)} words from {os.path.basename(stt_path)}).")
        except Exception as ass_err:
            print(f"[WARN] Kinetic ASS caption generation skipped: {ass_err}")

    # Generate DaVinci Resolve Timeline Markers EDL (for 1-click Timeline Markers Import)
    edl_path = os.path.join(output_dir, "project_markers.edl")
    if timelines:
        generate_edl_markers(timelines[0].get("markers", []), edl_path, fps=target_fps)
        
    # Generate Deterministic Remotion Composition Spec (for programmatic React rendering)
    remotion_path = os.path.join(output_dir, "remotion_timeline.json")
    if timelines:
        generate_remotion_spec(timelines[0], remotion_path, target_fps=target_fps, width=tl_width, height=tl_height)
        
    # Generate YouTube Shorts & Instagram Reels Social Publishing Suite
    try:
        from .narrative_engine import generate_social_publishing_package
    except ImportError:
        try:
            from herotake.narrative_engine import generate_social_publishing_package
        except ImportError:
            generate_social_publishing_package = None
            
    if generate_social_publishing_package:
        generate_social_publishing_package(script_data, output_dir, project_title=project_title)
    
    return manifest_path, fcpxml_path, edl_path

