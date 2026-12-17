"""Copy the training fonts, adding the two Guaraní glyphs a font may lack.

usage: python train/patch_fonts.py SRC_DIR DEST_DIR

Carlito (the metric clone of Calibri, common in Paraguayan PDFs) has no combining
tilde U+0303 and no saltillo U+A78C, so it could not draw g̃ or ꞌ. For such fonts:
  U+0303  a zero-width glyph built from the font's own spacing tilde, placed over
          the preceding 'g' the same way the font places it in 'atilde'
  U+A78C  mapped to the font's straight apostrophe
Fonts that already have both are copied unchanged. Needs fontTools.
"""

import shutil
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent


def tilde_offset(font: TTFont) -> int:
    """x of the tilde component inside 'atilde', or a centred guess."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    for c in getattr(glyf["atilde"], "components", []):
        if c.glyphName == "tilde":
            return c.x
    return (hmtx["a"][0] - hmtx["tilde"][0]) // 2


def patch(font: TTFont) -> bool:
    cmap = font.getBestCmap()
    if 0x0303 in cmap and 0xA78C in cmap:
        return False
    glyf, hmtx = font["glyf"], font["hmtx"]
    if 0x0303 not in cmap:
        adv_a, adv_g = hmtx["a"][0], hmtx["g"][0]
        comp = GlyphComponent()
        comp.glyphName, comp.flags = "tilde", 0x4  # ROUND_XY_TO_GRID
        comp.x, comp.y = tilde_offset(font) + (adv_g - adv_a) // 2 - adv_g, 0
        g = Glyph()
        g.numberOfContours, g.components = -1, [comp]
        order = font.getGlyphOrder() + ["uni0303"]
        font.setGlyphOrder(order)
        glyf.glyphOrder = order
        glyf["uni0303"] = g
        hmtx["uni0303"] = (0, 0)
        g.recalcBounds(glyf)
        hmtx["uni0303"] = (0, g.xMin)
        font["maxp"].numGlyphs = len(order)
        if "post" in font and hasattr(font["post"], "extraNames"):
            font["post"].extraNames.append("uni0303")
    for table in font["cmap"].tables:
        if table.isUnicode():
            if 0x0303 not in cmap:
                table.cmap[0x0303] = "uni0303"
            if 0xA78C not in cmap:
                table.cmap[0xA78C] = "quotesingle"
    return True


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, dest = Path(sys.argv[1]), Path(sys.argv[2])
    dest.mkdir(parents=True, exist_ok=True)
    for path in sorted(src.glob("*.ttf")):
        out = dest / path.name
        font = TTFont(path)
        if patch(font):
            font.save(out)
            print(f"{path.name}  patched")
        else:
            shutil.copyfile(path, out)


if __name__ == "__main__":
    main()
