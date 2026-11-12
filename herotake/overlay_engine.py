import os
import math
import json
import subprocess
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont, ImageFilter

try:
    from .config import FFMPEG_PATH
except ImportError:
    try:
        from herotake.config import FFMPEG_PATH
    except Exception:
        FFMPEG_PATH = "ffmpeg"

FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")

def get_kinetic_font(size=70, font_family="modern"):
    """
    Loads high-quality modern editorial fonts (Bebas Neue, Impact, Kaushan Script, Rock Salt, Permanent Marker, Georgia, Bahnschrift, Segoe UI).
    Supports:
      - 'bebas', 'condensed', 'anchor': Ultra-tall heavy sans for viral titles
      - 'script', 'brush', 'slicer', 'kaushan': Expressive handwritten brush & script fonts
      - 'rocksalt', 'street': Street-style raw dry-brush font
      - 'marker', 'permanentmarker': Sharp chiseled marker font
      - 'serif', 'heritage', 'subtitle': Classical elegant serif (Georgia)
      - 'impact': Heavy block sans
      - 'modern', 'cinematic': Clean sans (Bahnschrift, Segoe UI Semibold)
    """
    size = int(max(10, size))
    ff_lower = str(font_family).lower()

    if ff_lower in ("bebas", "condensed", "anchor"):
        candidates = [
            os.path.join(FONTS_DIR, "BebasNeue-Regular.ttf"),
            r"C:\Windows\Fonts\impact.ttf",
            r"C:\Windows\Fonts\ariblk.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf"
        ]
    elif ff_lower in ("script", "brush", "slicer", "kaushan"):
        candidates = [
            os.path.join(FONTS_DIR, "KaushanScript-Regular.ttf"),
            os.path.join(FONTS_DIR, "RockSalt-Regular.ttf"),
            os.path.join(FONTS_DIR, "PermanentMarker-Regular.ttf"),
            os.path.join(FONTS_DIR, "SedgwickAve-Regular.ttf"),
            r"C:\Windows\Fonts\Inkfree.ttf",
            r"C:\Windows\Fonts\segoescb.ttf",
            r"C:\Windows\Fonts\segoepr.ttf"
        ]
    elif ff_lower in ("rocksalt", "street"):
        candidates = [
            os.path.join(FONTS_DIR, "RockSalt-Regular.ttf"),
            os.path.join(FONTS_DIR, "PermanentMarker-Regular.ttf"),
            os.path.join(FONTS_DIR, "KaushanScript-Regular.ttf"),
            r"C:\Windows\Fonts\Inkfree.ttf"
        ]
    elif ff_lower in ("marker", "permanentmarker"):
        candidates = [
            os.path.join(FONTS_DIR, "PermanentMarker-Regular.ttf"),
            os.path.join(FONTS_DIR, "RockSalt-Regular.ttf"),
            os.path.join(FONTS_DIR, "KaushanScript-Regular.ttf")
        ]
    elif ff_lower in ("serif", "heritage", "subtitle"):
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf",
            r"C:\Windows\Fonts\georgia.ttf",
            "georgiab.ttf",
            "georgia.ttf"
        ]
    elif ff_lower in ("tag", "tag_regular", "regular", "non_bold", "clean", "location"):
        candidates = [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf",
            "segoeui.ttf",
            "arial.ttf"
        ]
    elif ff_lower == "impact":
        candidates = [
            r"C:\Windows\Fonts\impact.ttf",
            r"C:\Windows\Fonts\ariblk.ttf"
        ]
    else:  # modern / cinematic / default
        candidates = [
            r"C:\Windows\Fonts\bahnschrift.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\trebucbd.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\seguisb.ttf",
            "bahnschrift.ttf",
            "segoeuib.ttf",
            "trebucbd.ttf",
            "arialbd.ttf"
        ]
    for fn in candidates:
        if os.path.exists(fn):
            try:
                return ImageFont.truetype(fn, int(size))
            except Exception:
                pass
        try:
            return ImageFont.truetype(os.path.basename(fn), int(size))
        except Exception:
            continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None

def analyze_frame_luminance(image, sample_box=None):
    """
    Computes average perceived Rec.709 luminance (0.0 - 255.0) of a PIL Image.
    sample_box: optional (x1, y1, x2, y2)
    """
    if image is None:
        return 60.0
    try:
        if sample_box:
            w, h = image.size
            x1 = max(0, min(w - 1, int(sample_box[0])))
            y1 = max(0, min(h - 1, int(sample_box[1])))
            x2 = max(x1 + 1, min(w, int(sample_box[2])))
            y2 = max(y1 + 1, min(h, int(sample_box[3])))
            region = image.crop((x1, y1, x2, y2))
        else:
            region = image
            
        small = region.resize((48, 48)).convert("RGB")
        stat = np.array(small, dtype=np.float32)
        lum = 0.2126 * stat[:, :, 0] + 0.7152 * stat[:, :, 1] + 0.0722 * stat[:, :, 2]
        return float(np.mean(lum))
    except Exception:
        return 60.0

def create_kinetic_text_overlay(
    lines,  # list of tuples: [("TEXT", "#HEXCOLOR"), ...]
    canvas_w=720,
    canvas_h=1280,
    font_size=None,
    line_spacing_ratio=0.88,
    center_y_ratio=0.48,
    is_light_bg=False,
    tag_badge=None,
    tag_color="#FFC700",
    channel="disha",
    variant="hero_anchor",
    style="card",
    font_family="impact",
    show_background=False,
    output_png_path=None,
    anchor_text=None,
    script_text=None,
    subtitle_text=None,
    script_color=None,
    script_font="brush",
    tilt_degrees=-7.0,
    anchor_y_ratio=None,
    subtitle_y_ratio=None
):
    """
    Renders modern, content-adaptive branded kinetic overlays with transparent alpha.
    Styles:
      - 'kalyl_hybrid' / 'viral_duo' / 'street_brush_duo': Dual-font viral title formula (Impact/Bebas
        bold anchor + expressive brush script slicer + elegant Georgia serif narration subtitle).
      - 'floating_cinematic' (Default for Disha): Clean editorial typography (Bahnschrift/Segoe)
        floating over a silky soft scrim with multi-layer drop shadow. Zero opaque boxes.
      - 'frosted_glass': Modern semi-transparent card with subtle 1px border.
      - 'card': Classic rounded container plate.
      - 'none': Pure transparent canvas (no overlay graphics).
    """
    scale = canvas_w / 720.0
    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    if not lines or style == "none":
        if output_png_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_png_path)), exist_ok=True)
            img.save(output_png_path, "PNG")
        return img

    if font_size is None:
        font_size = int(44 * scale)

    # Auto-fit font size if any line exceeds 78% of canvas width (protecting YouTube Shorts safe zones)
    max_safe_w = canvas_w * 0.78
    for _ in range(5):
        font = get_kinetic_font(font_size, font_family=font_family)
        if font is None:
            break
        max_lw = 0
        for text, _ in lines:
            clean_text = str(text).strip().upper()
            try:
                if hasattr(font, "getbbox"):
                    bbox = font.getbbox(clean_text)
                    w = bbox[2] - bbox[0]
                elif hasattr(font, "getsize"):
                    w, _ = font.getsize(clean_text)
                else:
                    w = int(len(clean_text) * font_size * 0.5)
            except Exception:
                w = int(len(clean_text) * font_size * 0.5)
            if w > max_lw:
                max_lw = w
        if max_lw > max_safe_w and font_size > 28:
            shrink_factor = max_safe_w / max_lw
            font_size = max(28, int(font_size * shrink_factor))
        else:
            break

    head_font = get_kinetic_font(font_size, font_family=font_family)
    if head_font is None:
        head_font = ImageFont.load_default()

    # Determine fonts for tag and subline
    # Location tag font is strictly non-bold per user requirement ("location should not be bold")
    tag_font_size = max(12, int(font_size * 0.46))
    tag_font = get_kinetic_font(tag_font_size, font_family="tag_regular")
    
    sub_font_size = max(14, int(font_size * 0.60))
    sub_font = get_kinetic_font(sub_font_size, font_family=font_family)

    # -------------------------------------------------------------
    # STYLE: FLOATING CINEMATIC (No dark box, pure footage clarity)
    # -------------------------------------------------------------
    if style in ("floating_cinematic", "cinematic", "floating"):
        items = []  # list of (text, font, color, w, h, bbox)
        
        # 1. Category Tag (e.g. • CONNAUGHT PLACE •)
        if tag_badge and str(tag_badge).strip():
            raw_tag = str(tag_badge).strip().upper()
            tag_text = f"• {raw_tag} •"
            try:
                t_bbox = tag_font.getbbox(tag_text)
                tw = t_bbox[2] - t_bbox[0]
                th = t_bbox[3] - t_bbox[1]
            except Exception:
                tw, th = int(len(tag_text) * tag_font_size * 0.5), tag_font_size
                t_bbox = (0, 0, tw, th)
            items.append((tag_text, tag_font, tag_color, tw, th, t_bbox))

        # 2. Headline & Sublines
        for idx, (text, col) in enumerate(lines):
            clean_text = str(text).strip().upper()
            cur_font = head_font if idx == 0 else sub_font
            cur_col = col if idx == 0 else (col if col != "#FFFFFF" else "#E2E8F0")
            try:
                l_bbox = cur_font.getbbox(clean_text)
                lw = l_bbox[2] - l_bbox[0]
                lh = l_bbox[3] - l_bbox[1]
            except Exception:
                lw = int(len(clean_text) * (font_size if idx == 0 else sub_font_size) * 0.5)
                lh = font_size if idx == 0 else sub_font_size
                l_bbox = (0, 0, lw, lh)
            items.append((clean_text, cur_font, cur_col, lw, lh, l_bbox))

        item_gap = int(6 * scale)
        total_height = sum(it[4] for it in items) + item_gap * (len(items) - 1)
        
        start_y = int(canvas_h * center_y_ratio - (total_height / 2.0))
        start_y = max(int(45 * scale), min(int(canvas_h - total_height - 50 * scale), start_y))

        # Soft Transparent Gradient Scrim (Silky background gradient that preserves video luminosity)
        scrim_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim_img)
        if center_y_ratio >= 0.5:
            # Lower third gradient scrim
            scrim_top = max(0, start_y - int(70 * scale))
            scrim_h = canvas_h - scrim_top
            for y in range(scrim_top, canvas_h):
                factor = ((y - scrim_top) / float(max(1, scrim_h))) ** 1.35
                alpha = int(125 * factor)
                sdraw.line([(0, y), (canvas_w, y)], fill=(0, 0, 0, alpha))
        else:
            # Upper third gradient scrim
            scrim_bot = min(canvas_h, start_y + total_height + int(70 * scale))
            for y in range(0, scrim_bot):
                factor = ((scrim_bot - y) / float(max(1, scrim_bot))) ** 1.35
                alpha = int(125 * factor)
                sdraw.line([(0, y), (canvas_w, y)], fill=(0, 0, 0, alpha))

        # Multi-layer Gaussian Drop Shadows
        shadow_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        shd_draw = ImageDraw.Draw(shadow_img)
        
        cy = start_y
        for text, fnt, _, lw, lh, bbox in items:
            x = (canvas_w - lw) // 2 - bbox[0]
            y = cy - bbox[1]
            # Draw shadow text
            shd_draw.text((x + int(1 * scale), y + int(2 * scale)), text, font=fnt, fill=(0, 0, 0, 230))
            cy += lh + item_gap

        shadow_soft = shadow_img.filter(ImageFilter.GaussianBlur(radius=int(4 * scale)))

        # Foreground Text Layer
        text_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        tdraw = ImageDraw.Draw(text_img)
        
        cy = start_y
        for text, fnt, col, lw, lh, bbox in items:
            x = (canvas_w - lw) // 2 - bbox[0]
            y = cy - bbox[1]
            tdraw.text((x, y), text, font=fnt, fill=col)
            cy += lh + item_gap

        img = Image.alpha_composite(img, scrim_img)
        img = Image.alpha_composite(img, shadow_soft)
        img = Image.alpha_composite(img, text_img)

        if output_png_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_png_path)), exist_ok=True)
            tmp_path = output_png_path + ".tmp.png"
            try:
                img.save(tmp_path, "PNG")
                os.replace(tmp_path, output_png_path)
            except Exception:
                img.save(output_png_path, "PNG")

        return img

    # -------------------------------------------------------------
    # STYLE: KALYL HYBRID / VIRAL DUO / EDITORIAL DUO
    # Benchmark: @kalylsfilms & viral social font pairings (Serif/Display + Cursive Script)
    # -------------------------------------------------------------
    if style in ("kalyl_hybrid", "viral_duo", "street_brush_duo", "hybrid_brush", "kalyl", "vintage_duo", "retro_duo", "boutique_duo", "editorial_duo"):
        # Resolve text components
        anc_txt = str(anchor_text).strip() if anchor_text is not None else ""
        scr_txt = str(script_text).strip() if script_text is not None else ""
        sub_txt = str(subtitle_text).strip() if subtitle_text is not None else ""

        if not anc_txt and lines:
            anc_txt = str(lines[0][0]).strip()
        if not scr_txt and len(lines) > 1:
            scr_txt = str(lines[1][0]).strip()

        # If anchor has multiple words and script is empty, split last word into script
        if anc_txt and not scr_txt and len(lines) <= 1:
            words = anc_txt.split()
            if len(words) > 1:
                anc_txt = " \n".join([" ".join(words[:-1])]).strip()
                scr_txt = words[-1].capitalize()

        # Resolve colors with tailored viral duo presets
        if style in ("vintage_duo", "editorial_duo"):
            anc_col = "#7B1818"  # Deep Crimson
            scr_col = script_color or "#FFF6C5"  # Soft Butter Cream
        elif style in ("retro_duo", "boutique_duo"):
            anc_col = "#FFF6C5"  # Soft Butter Cream
            scr_col = script_color or "#7B1818"  # Deep Crimson
        else:
            anc_col = (lines[0][1] if lines else tag_color) or "#FFC700"
            if is_light_bg and anc_col.upper() in ("#FFFFFF", "#FFF", "#F8FAFC"):
                anc_col = "#121214"
            scr_col = script_color or (lines[1][1] if len(lines) > 1 else "#FFFFFF")
            if is_light_bg and scr_col.upper() in ("#FFFFFF", "#FFF", "#F8FAFC") and not anc_col.startswith("#FF"):
                scr_col = "#FF3B30"

        anc_y_ratio = anchor_y_ratio if anchor_y_ratio is not None else (center_y_ratio if center_y_ratio != 0.48 else (0.36 if sub_txt else 0.48))
        sub_y_ratio = subtitle_y_ratio if subtitle_y_ratio is not None else 0.80

        # Silky Background Scrim
        scrim_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim_img)

        if anc_txt:
            top_y = max(0, int(canvas_h * (anc_y_ratio - 0.22)))
            bot_y = min(canvas_h, int(canvas_h * (anc_y_ratio + 0.22)))
            h_span = max(1, bot_y - top_y)
            for y in range(top_y, bot_y):
                prog = (y - top_y) / float(h_span)
                alpha = int(72 * np.sin(prog * np.pi))
                sdraw.line([(0, y), (canvas_w, y)], fill=(0, 0, 0, alpha))

        if sub_txt:
            sub_scrim_top = max(0, int(canvas_h * 0.68))
            h_sub = max(1, canvas_h - sub_scrim_top)
            for y in range(sub_scrim_top, canvas_h):
                prog = ((y - sub_scrim_top) / float(h_sub)) ** 1.25
                alpha = int(90 * prog)
                sdraw.line([(0, y), (canvas_w, y)], fill=(0, 0, 0, alpha))

        # Fonts
        base_anchor_sz = int(94 * scale)
        base_script_sz = int(58 * scale)
        base_tag_sz = int(14 * scale)
        base_sub_sz = int(18 * scale)

        anchor_ff = "serif" if style == "vintage_duo" else ("impact" if style == "retro_duo" else "bebas")
        f_anchor = get_kinetic_font(base_anchor_sz, font_family=anchor_ff)
        f_script = get_kinetic_font(base_script_sz, font_family=script_font)
        f_tag = get_kinetic_font(base_tag_sz, font_family="tag_regular")
        f_sub = get_kinetic_font(base_sub_sz, font_family="serif")

        # 1. Category Tag Kicker
        tag_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        tdraw = ImageDraw.Draw(tag_img)
        tag_y = int(canvas_h * anc_y_ratio - int(48 * scale))

        if tag_badge and str(tag_badge).strip():
            tag_clean = f"• {str(tag_badge).strip().upper()} •"
            try:
                tb = f_tag.getbbox(tag_clean)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
            except Exception:
                tw, th = int(len(tag_clean) * base_tag_sz * 0.5), base_tag_sz
                tb = (0, 0, tw, th)
            tx = (canvas_w - tw) // 2 - tb[0]
            # Soft shadow
            tdraw.text((tx + int(1 * scale), tag_y + int(1 * scale)), tag_clean, font=f_tag, fill=(0, 0, 0, 200))
            tdraw.text((tx, tag_y), tag_clean, font=f_tag, fill=tag_color or "#E2E8F0")

        # 2. Anchor Block Text (Large Bebas/Impact)
        anchor_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        adraw = ImageDraw.Draw(anchor_img)
        anchor_shadow_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        as_draw = ImageDraw.Draw(anchor_shadow_img)

        anchor_clean = anc_txt.upper()
        if anchor_clean:
            # Auto-fit anchor font
            max_anc_w = canvas_w * 0.82
            cur_anc_sz = base_anchor_sz
            for _ in range(5):
                f_anchor = get_kinetic_font(cur_anc_sz, font_family="bebas")
                try:
                    ab = f_anchor.getbbox(anchor_clean)
                    aw, ah = ab[2] - ab[0], ab[3] - ab[1]
                except Exception:
                    aw, ah = int(len(anchor_clean) * cur_anc_sz * 0.45), cur_anc_sz
                    ab = (0, 0, aw, ah)
                if aw > max_anc_w and cur_anc_sz > 30:
                    cur_anc_sz = int(cur_anc_sz * (max_anc_w / float(aw)))
                else:
                    break

            ax = (canvas_w - aw) // 2 - ab[0]
            ay = int(canvas_h * anc_y_ratio - ah // 2) - ab[1]

            # Anchor drop shadow
            as_draw.text((ax + int(2 * scale), ay + int(4 * scale)), anchor_clean, font=f_anchor, fill=(0, 0, 0, 240))
            # Anchor text
            adraw.text((ax, ay), anchor_clean, font=f_anchor, fill=anc_col)
        else:
            ax, ay, aw, ah, ab = 0, int(canvas_h * anc_y_ratio), 0, 0, (0, 0, 0, 0)

        anchor_shadow_blur = anchor_shadow_img.filter(ImageFilter.GaussianBlur(radius=int(4.5 * scale)))

        # 3. Script / Slicer Accent (Overlaid across anchor)
        script_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        script_shadow_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

        script_clean = scr_txt.strip()
        if script_clean:
            max_scr_w = canvas_w * 0.76
            cur_scr_sz = base_script_sz
            for _ in range(5):
                f_script = get_kinetic_font(cur_scr_sz, font_family=script_font)
                try:
                    sb = f_script.getbbox(script_clean)
                    sw, sh = sb[2] - sb[0], sb[3] - sb[1]
                except Exception:
                    sw, sh = int(len(script_clean) * cur_scr_sz * 0.45), cur_scr_sz
                    sb = (0, 0, sw, sh)
                if sw > max_scr_w and cur_scr_sz > 24:
                    cur_scr_sz = int(cur_scr_sz * (max_scr_w / float(sw)))
                else:
                    break

            pad = int(45 * scale)
            script_patch = Image.new("RGBA", (sw + pad * 2, sh + pad * 2), (0, 0, 0, 0))
            sp_draw = ImageDraw.Draw(script_patch)

            # High-contrast separation stroke/halo around script
            stroke_w = int(max(2, 2.5 * scale))
            for dx in range(-stroke_w, stroke_w + 1):
                for dy in range(-stroke_w, stroke_w + 1):
                    if dx*dx + dy*dy <= stroke_w*stroke_w:
                        sp_draw.text((pad - sb[0] + dx, pad - sb[1] + dy), script_clean, font=f_script, fill=(12, 12, 16, 235))

            # Script text fill
            sp_draw.text((pad - sb[0], pad - sb[1]), script_clean, font=f_script, fill=scr_col)

            # Rotate with tilt
            rot_deg = float(tilt_degrees)
            if abs(rot_deg) > 0.1:
                rotated_script = script_patch.rotate(rot_deg, resample=Image.BICUBIC, expand=True)
            else:
                rotated_script = script_patch

            rw, rh = rotated_script.size
            script_cx = canvas_w // 2 + int(8 * scale)
            if anchor_clean:
                script_cy = ay + ab[1] + int(ah * 0.58)
            else:
                script_cy = int(canvas_h * anc_y_ratio)

            sx = script_cx - rw // 2
            sy = script_cy - rh // 2

            # Script shadow mask onto anchor
            alpha_mask = rotated_script.split()[3]
            black_patch = Image.new("RGBA", rotated_script.size, (0, 0, 0, 210))
            script_shadow_img.paste(black_patch, (sx + int(2 * scale), sy + int(3 * scale)), mask=alpha_mask)
            script_shadow_blur = script_shadow_img.filter(ImageFilter.GaussianBlur(radius=int(3 * scale)))
            script_img.paste(rotated_script, (sx, sy), mask=alpha_mask)
        else:
            script_shadow_blur = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

        # 4. Lower-Third Serif Subtitle (Georgia Narration Caption)
        sub_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        sub_draw = ImageDraw.Draw(sub_img)
        sub_shadow_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        sub_sdraw = ImageDraw.Draw(sub_shadow_img)

        if sub_txt:
            words = sub_txt.split()
            lines_wrapped = []
            cur_line = []
            max_sub_w = int(canvas_w * 0.82)
            for word in words:
                test_line = " ".join(cur_line + [word])
                try:
                    wb = f_sub.getbbox(test_line)
                    line_w = wb[2] - wb[0]
                except Exception:
                    line_w = int(len(test_line) * base_sub_sz * 0.5)
                if line_w > max_sub_w and cur_line:
                    lines_wrapped.append(" ".join(cur_line))
                    cur_line = [word]
                else:
                    cur_line.append(word)
            if cur_line:
                lines_wrapped.append(" ".join(cur_line))

            line_h = int(base_sub_sz * 1.35)
            total_sub_h = line_h * len(lines_wrapped)
            sub_start_y = int(canvas_h * sub_y_ratio - total_sub_h // 2)

            for i, line in enumerate(lines_wrapped):
                try:
                    lb = f_sub.getbbox(line)
                    lw = lb[2] - lb[0]
                except Exception:
                    lw = int(len(line) * base_sub_sz * 0.5)
                    lb = (0, 0, lw, base_sub_sz)
                lx = (canvas_w - lw) // 2 - lb[0]
                ly = sub_start_y + i * line_h - lb[1]
                # Shadow
                sub_sdraw.text((lx + int(1 * scale), ly + int(2 * scale)), line, font=f_sub, fill=(0, 0, 0, 230))
                # Fill
                sub_draw.text((lx, ly), line, font=f_sub, fill="#FFFFFF")

            sub_shadow_blur = sub_shadow_img.filter(ImageFilter.GaussianBlur(radius=int(3.5 * scale)))
        else:
            sub_shadow_blur = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

        # Composite in optical hierarchy
        img = Image.alpha_composite(img, scrim_img)
        img = Image.alpha_composite(img, tag_img)
        img = Image.alpha_composite(img, anchor_shadow_blur)
        img = Image.alpha_composite(img, anchor_img)
        img = Image.alpha_composite(img, script_shadow_blur)
        img = Image.alpha_composite(img, script_img)
        img = Image.alpha_composite(img, sub_shadow_blur)
        img = Image.alpha_composite(img, sub_img)

        if output_png_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_png_path)), exist_ok=True)
            tmp_path = output_png_path + ".tmp.png"
            try:
                img.save(tmp_path, "PNG")
                os.replace(tmp_path, output_png_path)
            except Exception:
                img.save(output_png_path, "PNG")

        return img

    # -------------------------------------------------------------
    # STYLE: FROSTED GLASS / CARD / DURGAPUJA (Translucent Minimalist Badge - Classic Durga Puja)
    # -------------------------------------------------------------
    line_metrics = []
    total_height = 0
    line_gap = int(font_size * (line_spacing_ratio - 1.0))

    max_text_w = 0
    for text, color in lines:
        clean_text = str(text).strip().upper()
        try:
            if head_font is not None and hasattr(head_font, "getbbox"):
                bbox = head_font.getbbox(clean_text)
                lw = bbox[2] - bbox[0]
                lh = bbox[3] - bbox[1]
            elif head_font is not None and hasattr(head_font, "getsize"):
                lw, lh = head_font.getsize(clean_text)
                bbox = (0, 0, lw, lh)
            else:
                lw = int(len(clean_text) * font_size * 0.5)
                lh = font_size
                bbox = (0, 0, lw, lh)
        except Exception:
            bbox = (0, 0, int(len(clean_text) * font_size * 0.5), font_size)
            lw = bbox[2]
            lh = bbox[3]
        line_metrics.append((clean_text, color, lw, lh, bbox))
        total_height += lh
        if lw > max_text_w:
            max_text_w = lw

    total_height += line_gap * (len(lines) - 1)
    
    start_y = int(canvas_h * center_y_ratio - (total_height / 2.0))
    start_y = max(int(60 * scale), min(int(canvas_h - total_height - 60 * scale), start_y))

    plate_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate_img)

    pad_x = int(24 * scale)
    pad_y = int(14 * scale)
    plate_w = min(int(canvas_w * 0.86), max_text_w + (pad_x * 2))
    plate_h = total_height + (pad_y * 2)
    plate_x = (canvas_w - plate_w) // 2
    plate_y = start_y - pad_y

    is_disha = (channel and "disha" in channel.lower())
    is_chopchop = (channel and "chop" in channel.lower())

    if is_disha:
        plate_bg = (14, 14, 18, 140) if not is_light_bg else (255, 255, 255, 210)
        border_col = (255, 199, 0, 100) if not is_light_bg else (212, 122, 0, 120)
    elif is_chopchop:
        plate_bg = (16, 20, 24, 160) if not is_light_bg else (255, 255, 255, 210)
        border_col = (249, 115, 22, 140) if not is_light_bg else (225, 29, 72, 140)
    else:
        plate_bg = (16, 16, 20, 140) if not is_light_bg else (255, 255, 255, 200)
        border_col = (255, 255, 255, 60) if not is_light_bg else (0, 0, 0, 60)

    if show_background:
        corner_r = int(14 * scale)
        plate_draw.rounded_rectangle(
            [plate_x, plate_y, plate_x + plate_w, plate_y + plate_h],
            radius=corner_r,
            fill=plate_bg,
            outline=border_col,
            width=int(max(1, 1.5 * scale))
        )
    else:
        # Soft transparent gradient scrim to preserve footage visibility and contrast without ANY visible card edges
        scrim_top = max(0, start_y - int(45 * scale))
        scrim_bot = min(canvas_h, start_y + total_height + int(50 * scale))
        for y in range(scrim_top, scrim_bot):
            prog = (y - scrim_top) / float(max(1, scrim_bot - scrim_top))
            alpha = int(72 * np.sin(prog * np.pi))
            plate_draw.line([(0, y), (canvas_w, y)], fill=(0, 0, 0, alpha))

    badge_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    badge_draw = ImageDraw.Draw(badge_img)
    if tag_badge and str(tag_badge).strip():
        clean_tag = str(tag_badge).strip().upper()
        if tag_font:
            if show_background:
                try:
                    tb_box = tag_font.getbbox(clean_tag)
                    tb_w = tb_box[2] - tb_box[0]
                    tb_h = tb_box[3] - tb_box[1]
                except Exception:
                    tb_w, tb_h = int(len(clean_tag) * 11), 16
                    tb_box = (0, 0, tb_w, tb_h)
                    
                pill_pad_x = int(12 * scale)
                pill_pad_y = int(4 * scale)
                pill_w = tb_w + (pill_pad_x * 2)
                pill_h = tb_h + (pill_pad_y * 2)
                pill_x = (canvas_w - pill_w) // 2
                pill_y = plate_y - pill_h - int(6 * scale)
                
                badge_bg = (255, 255, 255, 210) if is_light_bg else (20, 20, 26, 200)
                badge_draw.rounded_rectangle(
                    [pill_x, pill_y, pill_x + pill_w, pill_y + pill_h],
                    radius=int(6 * scale),
                    fill=badge_bg,
                    outline=border_col,
                    width=1
                )
                tx = pill_x + pill_pad_x - tb_box[0]
                ty = pill_y + pill_pad_y - tb_box[1]
                badge_text_color = "#D47A00" if is_light_bg else tag_color
                badge_draw.text((tx, ty), clean_tag, font=tag_font, fill=badge_text_color)
            else:
                # Clean floating category kicker with bullet dots (no pill container box)
                tag_display = f"• {clean_tag} •"
                try:
                    tb_box = tag_font.getbbox(tag_display)
                    tb_w = tb_box[2] - tb_box[0]
                    tb_h = tb_box[3] - tb_box[1]
                except Exception:
                    tb_w, tb_h = int(len(tag_display) * 11), 16
                    tb_box = (0, 0, tb_w, tb_h)
                tx = (canvas_w - tb_w) // 2 - tb_box[0]
                ty = start_y - tb_h - int(10 * scale) - tb_box[1]
                badge_text_color = "#D47A00" if is_light_bg else tag_color
                # Soft shadow
                badge_draw.text((tx + int(1 * scale), ty + int(1.5 * scale)), tag_display, font=tag_font, fill=(0, 0, 0, 210))
                badge_draw.text((tx, ty), tag_display, font=tag_font, fill=badge_text_color)

    shadow_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_img)

    curr_y = start_y
    for text, color, lw, lh, bbox in line_metrics:
        x = (canvas_w - lw) // 2 - bbox[0]
        y = curr_y - bbox[1]
        shadow_draw.text((x + int(1 * scale), y + int(2 * scale)), text, font=head_font, fill=(0, 0, 0, 220))
        curr_y += lh + line_gap

    shadow_soft = shadow_img.filter(ImageFilter.GaussianBlur(radius=int(4 * scale)))

    img = Image.alpha_composite(img, plate_img)
    img = Image.alpha_composite(img, shadow_soft)
    img = Image.alpha_composite(img, badge_img)

    text_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_img)

    curr_y = start_y
    for text, color, lw, lh, bbox in line_metrics:
        x = (canvas_w - lw) // 2 - bbox[0]
        y = curr_y - bbox[1]
        text_draw.text((x, y), text, font=head_font, fill=color)
        curr_y += lh + line_gap

    final_overlay = Image.alpha_composite(img, text_img)

    if output_png_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_png_path)), exist_ok=True)
        tmp_path = output_png_path + ".tmp.png"
        try:
            final_overlay.save(tmp_path, "PNG")
            os.replace(tmp_path, output_png_path)
        except Exception:
            final_overlay.save(output_png_path, "PNG")

    return final_overlay

def extract_video_frame_sample(video_path, timestamp_sec=1.0, canvas_w=480, canvas_h=854):
    """
    Extracts a single representative video frame as a PIL Image in-process via OpenCV.
    """
    if not os.path.exists(video_path):
        return None
    try:
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        target_f = max(0, int(timestamp_sec * fps))
        cap.set(cv2.CAP_PROP_POS_FRAMES, target_f)
        ret, frame = cap.read()
        cap.release()
        if ret and frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            pil_img = pil_img.resize((canvas_w, canvas_h), Image.Resampling.BILINEAR)
            return pil_img.convert("RGBA")
    except Exception:
        pass
    return None

def generate_project_overlays(
    segments,
    output_dir,
    aspect="9:16",
    target_fps=60.0,
    timeline_res="480p",
    channel="disha"
):
    """
    Generates dynamic branded kinetic overlays with channel signatures and variant layouts.
    Produces:
      - 32-bit transparent RGBA PNG files in <output_dir>/overlays/
      - Real-footage composite preview JPEGs in <output_dir>/overlays/previews/
      - Animation metadata (gentle zoom scale: 1.0 -> 1.05) for Resolve FCPXML rendering.
    """
    overlays_dir = os.path.join(output_dir, "overlays")
    previews_dir = os.path.join(overlays_dir, "previews")
    os.makedirs(overlays_dir, exist_ok=True)
    os.makedirs(previews_dir, exist_ok=True)
    
    if timeline_res == "720p":
        canvas_w, canvas_h = (720, 1280) if aspect == "9:16" else (1280, 720)
    elif timeline_res == "1080p":
        canvas_w, canvas_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    else:  # default 480p
        canvas_w, canvas_h = (480, 854) if aspect == "9:16" else (854, 480)
    scale = canvas_w / 720.0
    
    # Load overlay_style preference from directorial_plan.json if present
    plan_style = None
    plan_file = os.path.join(output_dir, "directorial_plan.json")
    if os.path.exists(plan_file):
        try:
            with open(plan_file, "r", encoding="utf-8") as pf:
                p_data = json.load(pf)
                plan_style = p_data.get("overlay_style")
        except Exception:
            pass

    overlay_entries = []
    accumulated_frames = 0
    target_fps = float(target_fps)
    
    sample_jobs = []
    for idx, seg in enumerate(segments):
        clip_p = seg.get('clip_path') or ""
        st_sec = float(seg.get('start_sec', 0.0))
        sample_jobs.append((idx, clip_p, st_sec + 0.8))

    sample_frames_map = {}
    with ThreadPoolExecutor(max_workers=min(4, max(1, len(sample_jobs)))) as executor:
        futures = {
            executor.submit(extract_video_frame_sample, clip_p, ts, canvas_w, canvas_h): idx
            for idx, clip_p, ts in sample_jobs
        }
        for fut in futures:
            idx = futures[fut]
            try:
                sample_frames_map[idx] = fut.result()
            except Exception:
                sample_frames_map[idx] = None

    for idx, seg in enumerate(segments):
        seq = idx + 1
        dur = float(seg.get('duration_sec', 4.0))
        dur_frames = int(round(dur * target_fps))
        record_frame = accumulated_frames if 'record_frame' not in seg else seg['record_frame']
        
        sample_frame = sample_frames_map.get(idx)
        
        # 1. Smart Adaptive Vertical Framing
        role_str = str(seg.get('role', '')).lower()
        vis_desc = str(seg.get('visual_description', '')).lower()
        ov_custom = seg.get('overlay') or {}
        ov_pos = str(ov_custom.get('position', '')).lower()
        
        if 'y_ratio' in ov_custom:
            target_y_ratio = float(ov_custom['y_ratio'])
        elif 'center_y_ratio' in ov_custom:
            target_y_ratio = float(ov_custom['center_y_ratio'])
        elif ov_pos in ('top', 'upper', 'high'):
            target_y_ratio = 0.18
        elif ov_pos in ('bottom', 'lower', 'low'):
            target_y_ratio = 0.74
        elif ov_pos in ('center', 'middle'):
            target_y_ratio = 0.48
        elif any(k in role_str for k in ('climax', 'hero', 'darshan')):
            target_y_ratio = 0.18  # Hero subject centered, place title in upper third
        else:
            target_y_ratio = 0.74  # Lower third safe zone
            
        # 2. Background Luminance & Contrast
        text_y_box = (
            canvas_w * 0.08,
            canvas_h * max(0.04, target_y_ratio - 0.16),
            canvas_w * 0.92,
            canvas_h * min(0.96, target_y_ratio + 0.16)
        )
        bg_lum = analyze_frame_luminance(sample_frame, text_y_box)
        is_light_bg = (bg_lum > 155.0)
        
        # 3. Contextual Palette Accents
        custom_accent = ov_custom.get('accent_color')
        if custom_accent:
            accent_hex = custom_accent
        elif "chop" in str(channel).lower():
            accent_hex = "#F97316"  # Flame Orange
        elif any(k in (role_str + vis_desc) for k in ('nature', 'mountain', 'green', 'himalayan', 'tree')):
            accent_hex = "#00E676"  # Emerald
        elif any(k in (role_str + vis_desc) for k in ('water', 'river', 'waterfall', 'rain', 'mist')):
            accent_hex = "#00E5FF"  # Ice Cyan
        elif any(k in (role_str + vis_desc) for k in ('fire', 'flame', 'night', 'durga', 'festival', 'temple', 'lantern')):
            accent_hex = "#FF9100"  # Flame Amber
        else:
            accent_hex = "#FFC700"  # Signature Ember Gold
            
        primary_hex = "#121214" if is_light_bg else "#FFFFFF"
        if is_light_bg and accent_hex == "#FFC700":
            accent_hex = "#D47A00"
            
        # 4. Variant Selection
        if "chop" in str(channel).lower():
            if idx == 0:
                variant = "recipe_hook"
            elif any(k in role_str for k in ("step", "action", "cook")):
                variant = "timer_badge"
            else:
                variant = "flavor_note"
        else:
            if idx == 0:
                variant = "hero_anchor"
            elif any(k in role_str for k in ("establishing", "scale", "context")):
                variant = "location_stat"
            elif any(k in role_str for k in ("climax", "hero", "darshan")):
                variant = "darshan_sacred"
            else:
                variant = "hero_anchor"

        # 5. Build Typography Lines
        lines = []
        if ov_custom.get('lines') and isinstance(ov_custom['lines'], list):
            lines = ov_custom['lines']
            headline = lines[0][0] if lines else "HIGHLIGHT"
            subline = lines[1][0] if len(lines) > 1 else ""
            tag = ov_custom.get('tag') or ""
        else:
            headline = ov_custom.get('headline') or seg.get('role') or "HIGHLIGHT"
            subline = ov_custom.get('subline') or ""
            tag = ov_custom.get('tag') or ""
            
            clean_tag = tag.split()[-1] if tag and len(tag.split()) > 1 else tag
            
            if headline and subline:
                lines = [
                    (headline.upper(), primary_hex),
                    (subline.upper(), accent_hex)
                ]
            elif headline:
                words = headline.upper().split()
                if len(words) > 1:
                    lines = [
                        (" ".join(words[:-1]), primary_hex),
                        (words[-1], accent_hex)
                    ]
                else:
                    lines = [(headline.upper(), accent_hex)]
            else:
                lines = [("CINEMATIC", primary_hex), ("MOMENT", accent_hex)]
                
        role_tag = seg.get('role', 'cut').lower()
        role_slug = "".join(c for c in role_tag if c.isalnum())[:8] or "shot"
        filename = f"overlay_s{seq:02d}_{role_slug}_kinetic.png"
        filepath = os.path.join(overlays_dir, filename)
        
        custom_fs = ov_custom.get('font_size')
        active_font_size = int(custom_fs * scale) if custom_fs else int(44 * scale)
        
        # Style determination: segment override > plan override > Durga Puja card default
        active_style = ov_custom.get('style') or plan_style or "card"
        custom_font_family = ov_custom.get('font_family') or ("impact" if active_style in ("card", "durgapuja", "frosted_glass") else "modern")

        # Extract Kalyl hybrid duo and background properties
        anchor_val = ov_custom.get('anchor')
        script_val = ov_custom.get('script')
        sub_text_val = ov_custom.get('subtitle') or seg.get('suggested_voiceover')
        script_col_val = ov_custom.get('script_color')
        script_font_val = ov_custom.get('script_font') or "brush"
        tilt_val = ov_custom.get('tilt', -7.0)
        show_bg_val = ov_custom.get('show_background', False)

        # Render transparent kinetic overlay PNG
        overlay_img = create_kinetic_text_overlay(
            lines,
            canvas_w=canvas_w,
            canvas_h=canvas_h,
            font_size=active_font_size,
            center_y_ratio=target_y_ratio,
            is_light_bg=is_light_bg,
            tag_badge=tag if tag else None,
            tag_color=accent_hex,
            channel=channel,
            variant=variant,
            style=active_style,
            font_family=custom_font_family,
            show_background=show_bg_val,
            output_png_path=filepath,
            anchor_text=anchor_val,
            script_text=script_val,
            subtitle_text=sub_text_val,
            script_color=script_col_val,
            script_font=script_font_val,
            tilt_degrees=tilt_val
        )
        
        # Render real-footage composite preview JPEG
        preview_filename = f"preview_overlay_{seq:02d}.jpg"
        preview_filepath = os.path.join(previews_dir, preview_filename)
        
        if sample_frame:
            comp = Image.alpha_composite(sample_frame, overlay_img)
            comp.convert("RGB").save(preview_filepath, "JPEG", quality=92)
        else:
            dark_bg = Image.new("RGBA", (canvas_w, canvas_h), (20, 22, 28, 255))
            comp = Image.alpha_composite(dark_bg, overlay_img)
            comp.convert("RGB").save(preview_filepath, "JPEG", quality=90)
            
        if idx == 0 or any(k in role_str for k in ('hook', 'first', 'intro')):
            entry_delay_frames = 0
        else:
            entry_delay_frames = min(int(round(0.15 * target_fps)), int(round(dur_frames * 0.15)))
            
        card_dur_frames = min(dur_frames - entry_delay_frames, int(round(2.5 * target_fps)))
        card_dur_frames = max(int(round(0.8 * target_fps)), card_dur_frames)
        
        overlay_entries.append({
            "sequence": seq,
            "filename": filename,
            "filepath": filepath,
            "headline": lines[0][0] if lines else "HIGHLIGHT",
            "subline": lines[1][0] if len(lines) > 1 else "",
            "tag": tag,
            "center_y_ratio": target_y_ratio,
            "is_light_bg": is_light_bg,
            "duration_frames": card_dur_frames,
            "entry_delay_frames": entry_delay_frames,
            "record_frame": record_frame + entry_delay_frames,
            "channel": channel,
            "variant": variant,
            # Animation metadata for DaVinci Resolve rendering
            "animation_type": "gentle_zoom",
            "start_scale": 1.0,
            "end_scale": 1.05
        })
        accumulated_frames += dur_frames
        
    return overlay_entries

