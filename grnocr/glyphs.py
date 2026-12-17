"""Fold look-alike glyphs onto the Guaraní letter they stand for.

Stock models have no ẽ ĩ ũ ỹ g̃ (or only some of them) and print the nearest
glyph they know: ï for ĩ, ÿ for ỹ, ğ or ỡ for g̃ and so on. None of these
glyphs occur in Guaraní or Spanish, so the mapping is safe for both. The
fine-tuned grn model does not need it.
"""

import unicodedata

G = "g\u0303"
GLYPHS = {
    "ë": "ẽ", "ē": "ẽ", "ï": "ĩ", "ī": "ĩ", "î": "ĩ", "ū": "ũ", "û": "ũ", "ÿ": "ỹ", "ŷ": "ỹ",
    "ğ": G, "ĝ": G, "ġ": G, "ỡ": G,
    "Ë": "Ẽ", "Ē": "Ẽ", "Ï": "Ĩ", "Ī": "Ĩ", "Î": "Ĩ", "Ū": "Ũ", "Û": "Ũ", "Ÿ": "Ỹ", "Ŷ": "Ỹ",
    "Ğ": "G\u0303", "Ĝ": "G\u0303", "Ġ": "G\u0303",
}


def fix_glyphs(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return "".join(GLYPHS.get(c, c) for c in text)
