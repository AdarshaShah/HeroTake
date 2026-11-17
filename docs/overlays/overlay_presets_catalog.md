# 🎬 Master Overlay Selector & Presets Catalog

This catalog documents the curated aesthetic combinations synthesized from the **editorial serif + bold punch sans-serif** typography of *"Something for everyday"* and the **diffuse backlight halo shadow** of *"Gaming Café"*.

All presets feature the **editorial interlock** (Line 1 italic descenders overlapping Line 2 by `14px – 18px`), creating high-end magazine depth with zero comic-book outlines.

---

## 🎨 Curated Combinations Matrix

| # | Preset Name | Genre & Tone | Line 1 (Accent Serif Italic) | Line 2 (Punch Sans-Serif) | Shadow / Halo Physics |
|---|-------------|--------------|------------------------------|---------------------------|-----------------------|
| **01** | **Everyday Gold** | Modern Creator / Tech / Daily Vlogs | `#FFFFFF` (Pure Crisp White) | `#F9D807` (Electric Canary Yellow) | 16px Pure White Diffuse Halo + Deep Dark Ambient |
| **02** | **Arcade Neon** | Gaming / Hindi Banter / Viral Hooks | `#FFFFFF` (Pure White) | `#F71735` (Hyper Coral Red) | 18px High-Intensity White Bloom + Deep Void Shadow |
| **03** | **Sunset Road Trip** | Travel / CineVlog (*Disha Mil Hi Gayi*) | `#FFF8E7` (Warm Butter Ivory) | `#FF7A45` (Warm Terracotta Orange) | 16px Golden Dusk Halo + Burnt Umber Ambient Shadow |
| **04** | **Acid Cyber** | High-Energy Reviews / Future Tech | `#FFFFFF` (Pure White) | `#D4FF00` (Electric Acid Lime) | 14px Electric Lime Glow + Deep Void Black |
| **05** | **Quiet Luxury** | Architectural Tours / Minimalist Vogue | `#F4E0A5` (Champagne Gold) | `#FFFFFF` (Platinum White) | 12px Champagne Mist Shadow + Soft Feather Falloff |
| **06** | **Chili Bistro** | Culinary / Street Food (*Chop Chop Ready*) | `#FFFFFF` (Crisp Milk White) | `#FF3B30` (Searing Chili Red) | 16px Warm Flame Halo + Charcoal Smoke Drop Shadow |
| **07** | **Tokyo Cobalt** | Night Drives / Cityscapes / Cyberpunk | `#FFFFFF` (Pure White) | `#00E5FF` (Electric Cobalt Blue) | 16px Cyan Neon Back-Radiance + Deep Noir Shadow |
| **08** | **Western Ghats** | Nature Road Trips / Hill Stations / Rainforest | `#F8FAF0` (Ivory Dew) | `#00F59B` (Vivid Emerald Mint) | 16px Rainforest Ambient Halo + Deep Moss Shadow |

---

## 🖼️ Visual Reference Render
High-resolution 1080p side-by-side comparison sheet:
👉 **[overlay_combinations_showcase.png](file:///C:/Users/91947/.gemini/antigravity/brain/56c847f3-beff-4bf0-a1ce-e712f7da9f55/overlay_combinations_showcase.png)**

---

## 🛠️ DaVinci Resolve Text+ Universal Implementation

### Method A: Single Text+ Node (Fastest)
1. Add a **Text+** generator to your timeline.
2. In the **Text** tab:
   * **Line 1**: Font: *Georgia* (or *Playfair Display*), Style: *Italic*, Size: `0.065`.
   * **Line 2**: Font: *Arial Black* (or *Montserrat Black*), Style: *Black / 900*, Size: `0.085`.
   * **Line Spacing**: Set to **`0.780 – 0.820`** (this pulls Line 2 up under Line 1's descenders).
3. In the **Shading** tab:
   * **Element 1 (Text Fill)**: Select Line 1 text $\to$ apply Line 1 Color. Select Line 2 text $\to$ apply Line 2 Color.
   * **Element 2 (The Gaming Café Halo)**:
     * Enable: `On`
     * Appearance: `Text Fill`
     * Color: White (`1.0, 1.0, 1.0`)
     * Softness X & Y: `16.0 / 16.0`
     * Glow: `0.650`
   * **Element 3 (Ambient Drop Shadow)**:
     * Enable: `On`
     * Offset Y: `-0.008`
     * Softness X & Y: `12.0 / 12.0`
     * Opacity: `0.880`

### Method B: Dual Track Layering (True Magazine Depth)
* **Track V2 (Foreground)**: Line 1 Text+ (Serif Italic in White / Accent).
* **Track V1 (Background)**: Line 2 Text+ (Heavy Sans in Punch Color).
* In the Inspector for Track V1, shift **Position Y** up by `+0.018` to tuck beneath Line 1. Line 1's soft drop shadow will cast directly onto Line 2.
