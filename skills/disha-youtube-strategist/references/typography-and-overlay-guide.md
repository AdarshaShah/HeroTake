# Typography, Font Pairings & Overlay Color Guide (Instagram Reel Ref + HeroTake Engine)

- **Source Inspiration**: `@swarikaandaditya` — *Un-gatekeeping How We Create Cinematic Reels (EP05)* (`https://www.instagram.com/reel/DhStqf2R2Sx/`)
- **Core Principle**: The secret isn't memorizing random fonts—it's **mood-matched font pairing**, **weight/scale contrast**, **clean two-color combinations**, **crisp zero-blur shadows**, and **social safe-zone discipline**.

---

## 1. Signature Font Roster & Installed Local Assets (`HeroTake/herotake/fonts/`)

| Reel Font Name | Role / Feel | Installed Open-Source Match in `herotake/fonts/` | Commercial Source (Optional) |
| :--- | :--- | :--- | :--- |
| **Larken** | Editorial bold serif | `Fraunces-Bold.ttf` / `PlayfairDisplay-Bold.ttf` | Commercial / Creative Market |
| **Montserrat** | Clean tracked all-caps sans | `Montserrat-Bold.ttf`, `Montserrat-Regular.ttf` *(Exact)* | `fonts.google.com` |
| **Snell Roundhand** | Flowing classy calligraphy | `AlexBrush-Regular.ttf`, `GreatVibes-Regular.ttf` | macOS system / font repos |
| **Avenir** | Airy geometric sans | `Jost-Light.ttf`, `Jost-Variable.ttf` | Linotype / macOS |
| **Cooper Black** | Chunky playful rounded serif | `Shrikhand-Regular.ttf`, `TitanOne-Regular.ttf` | `dafont.com` / Adobe Fonts |
| **Bricolage Grotesk** | Quirky expressive sans | `BricolageGrotesk-Bold.ttf`, `BricolageGrotesk-Regular.ttf` *(Exact)* | `fonts.google.com` |
| **A Song for Jennifer** | Handwritten casual note | `Caveat-Variable.ttf`, `Segoe Script` | `dafont.com` |
| **Swell** | Warm brush signature | `Caveat-Variable.ttf`, `KaushanScript-Regular.ttf` | `dafont.com` / Creative Market |

*(Tip from Reel: browse free fonts at `dafont.com`, `fontspace.com`, `fonts.google.com`; study real-world pairings at `typewolf.com` and `featuredtype.com`.)*

---

## 2. When to Use What: The 3 Mood Font Pairings

| Mood Preset Key | Heading + Subheading | Visual Vibe | When to Use in *Disha Mil Hi Gayi* & HeroTake |
| :--- | :--- | :--- | :--- |
| **`editorial_larken_montserrat`** | **Larken / Fraunces** (Bold Serif) + **MONTSERRAT** (All-Caps Tracked Sans) | **`- EDITORIAL -`** Thoughtful, cinematic, grounded | Chapter cards, mountain landscapes, UNESCO heritage train, monastery/temple reflections, storytelling intros |
| **`classy_roundhand_avenir`** | **Snell Roundhand / Alex Brush** (Script) + **Avenir / Jost Light** (Clean Sans) | **`- CLASSY -`** Romantic, elevated, timeless | Couple anniversary moments, Glass Geodome reveals, candlelight dinners, cozy cafés (`Glenary's`), outro journal headers |
| **`playful_cooper_bricolage`** | **Cooper Black / Shrikhand** (Chunky Serif) + **Bricolage Grotesk** (Quirky Sans) | **`- PLAYFUL -`** Fun, energetic, lighthearted | Couple banter hooks, street food (`Momos`), monkey alerts (`Mahakal`), transit mishaps, comedy pattern interrupts |

---

## 3. Text Hook Contrast & Hierarchy Law
- Never set an entire hook in one uniform weight and size.
- **Scale + Weight Pop**: Make the curiosity trigger huge & bold (e.g., **`5 MOVIES`** / **`6 MONTHS`** / **`RS 150`**) paired with smaller, lighter supporting copy underneath (*`that make you want to QUIT society`* / *`fallback trip to Darjeeling`*).

---

## 4. Curated Two-Color Overlay Palettes (`OVERLAY_SELECTOR_PRESETS`)

| Preset Key | Color 1 (Primary) | Color 2 (Accent / Highlight) | When to Use |
| :--- | :--- | :--- | :--- |
| **`editorial_blue_gray`** | **Muted Blue** (`#7FA8C9`) | **Soft Gray** (`#E5E7EB`) | Misty hills, morning chill, calm lakes, thoughtful mountain chapters |
| **`hook_lemon_gray`** | **Deep Gray** (`#2D3138` / `#F3F4F6` card) | **Lemon Yellow** (`#F9E547`) | High-contrast opening text hooks, practical prices/tips, urgent callouts |
| **`sunset_burnt_mustard`** | **Burnt Orange** (`#D95D39`) | **Mustard Yellow** (`#F0B429`) | Golden-hour sunset views, warm café lights, autumn/tea-garden glow |

*(Keep active `Road Trip` `#FFF8E7` + `#FF7A45` as Disha's warm cream-terracotta companion preset.)*

---

## 5. Readability Formula: Crisp Drop Shadow & Safe Zones
- **Crisp Black Shadow (`Blur = 0`)**:
  - Fill Color: **Black (`#000000`)**
  - **Opacity**: **`75%`**
  - **Blur**: **`0`** *(keeps letters razor-sharp over moving footage instead of muddy gray fog)*
  - **Distance**: **`4.0 px`** | **Angle**: **`315°`** (bottom-right offset)
- **Strict Safe Zone**: Keep all lower-thirds & text hooks well clear of YouTube/Instagram bottom descriptions, right-edge share/like icons (`120px`), and top status bar (`250px`).
