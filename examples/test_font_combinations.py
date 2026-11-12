import os
from herotake.overlay_engine import (
    FONT_COMBINATIONS,
    ALL_SIGNATURE_FONTS,
    HISTORICAL_FONTS,
    resolve_font_pair,
    get_kinetic_font,
    create_kinetic_text_overlay
)

def run_font_tests():
    out_dir = os.path.join(os.path.dirname(__file__), "font_tests")
    os.makedirs(out_dir, exist_ok=True)
    print(f"Testing font combinations in: {out_dir}")

    print("\n--- 1. Testing Font Availability & Resolution ---")
    for f in ALL_SIGNATURE_FONTS:
        font_obj = get_kinetic_font(40, font_family=f)
        print(f"  [Font] {f:<18} -> Loaded successfully: {font_obj is not None}")

    print("\n--- 2. Testing Font Combinations ---")
    test_combos = [
        ("dreamer_engagement", "Your next Date Spot at", "SOY YUM"),
        ("syne_kith", "Secret Rooftop Sunset at", "AURA LOUNGE"),
        ("lavonia_collidge", "Artisanal Coffee & Bakes at", "THE GRAIN CO"),
        ("nigelina_newicon", "Street Style Kathi Rolls at", "KOLKATA SPICE"),
        ("bebas_kaushan", "Historical Classic Viral Duo", "CHOP CHOP"),
        ("impact_rocksalt", "Historical Gritty Street Hook", "HOT WOK")
    ]

    for combo_slug, header, title in test_combos:
        anc, scr, info = resolve_font_pair(combo_slug)
        name = info["name"] if info else combo_slug
        print(f"  [Combo] {name}: Anchor='{anc}', Script='{scr}'")
        
        # Test Creative Glow
        out_glow = os.path.join(out_dir, f"test_{combo_slug}_glow.png")
        create_kinetic_text_overlay(
            lines=[(header, "#FFE8D6"), (title, "#FFFFFF")],
            style="creative_glow",
            font_combo=combo_slug,
            anchor_text=title,
            script_text=header,
            output_png_path=out_glow
        )
        assert os.path.exists(out_glow), f"Failed to create {out_glow}"
        print(f"    -> Generated Creative Glow: {out_glow}")

        # Test Kalyl Hybrid
        out_hybrid = os.path.join(out_dir, f"test_{combo_slug}_hybrid.png")
        create_kinetic_text_overlay(
            lines=[(header, "#FFE8D6"), (title, "#FFFFFF")],
            style="kalyl_hybrid",
            font_combo=combo_slug,
            anchor_text=title,
            script_text=header,
            subtitle_text="Authentic flavors in every single bite",
            tag_badge="POPULAR SPOT",
            output_png_path=out_hybrid
        )
        assert os.path.exists(out_hybrid), f"Failed to create {out_hybrid}"
        print(f"    -> Generated Kalyl Hybrid: {out_hybrid}")

    print("\nAll 6 font combinations passed 100% cleanly!")

if __name__ == "__main__":
    run_font_tests()
