"""Diacritic-only post-correction against a Guaraní wordlist.

A word is changed only when (a) it is not a known word, (b) it holds a glyph
that is not standard Guaraní or Spanish (ï ÿ ğ û ...), and (c) exactly one known
word has the same diacritic-free skeleton. The skeleton classes follow the MAP
lines of the LibreOffice gug hunspell .aff (a/á/ã, e/é/ẽ, i/í/ĩ, o/ó/õ, u/ú/ũ,
y/ý/ỹ, g/g̃) plus the confusions OCR models actually make.

Known words = gug.dic headwords + any extra wordlists (one word per line,
anything after a tab is ignored).
"""

import re
import unicodedata
from pathlib import Path

WORD = re.compile(r"[^\W\d_](?:[\w\u0303’'ꞌ-]*[^\W\d_\u2019'-])?|[^\W\d_]", re.U)
SKEL = {"á": "a", "ã": "a", "à": "a", "â": "a", "é": "e", "ẽ": "e", "ë": "e", "ê": "e", "í": "i", "ĩ": "i",
        "ï": "i", "î": "i", "ó": "o", "õ": "o", "ö": "o", "ỡ": "o", "ô": "o", "ú": "u", "ũ": "u", "ü": "u",
        "û": "u", "ý": "y", "ỹ": "y", "ÿ": "y", "ŷ": "y", "ğ": "g", "ĝ": "g"}
STANDARD = set("abcdefghijklmnopqrstuvwxyzáéíóúýñüãẽĩõũỹ'-\u0303")
APOS = str.maketrans({"’": "'", "‘": "'", "ꞌ": "'", "ʼ": "'"})


def normalize(word: str) -> str:
    return unicodedata.normalize("NFC", word).lower().translate(APOS)


def skeleton(word: str) -> str:
    w = normalize(word).replace("\u0303", "")
    return "".join(SKEL.get(c, c) for c in w)


def read_words(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if path.suffix == ".dic" and lines and lines[0].strip().isdigit():
        lines = lines[1:]  # hunspell .dic: first line is the word count
    return [ln.split("\t")[0].split("/")[0].strip() for ln in lines if ln.strip()]


class Corrector:
    def __init__(self, *wordlists: Path):
        self.known: set[str] = set()
        self.by_skeleton: dict[str, set[str]] = {}
        for path in wordlists:
            for w in read_words(path):
                k = normalize(w)
                if all(c in STANDARD for c in k):
                    self.known.add(k)
                    self.by_skeleton.setdefault(skeleton(k), set()).add(k)

    def word(self, w: str) -> str:
        k = normalize(w)
        if k in self.known or all(c in STANDARD for c in k):
            return w
        cands = self.by_skeleton.get(skeleton(k), set())
        if len(cands) != 1:
            return w
        c = next(iter(cands))
        # keep the OCR'd apostrophe style and capitalisation
        if "’" in w:
            c = c.replace("'", "’")
        if w.isupper() and len(w) > 1:
            c = c.upper()
        elif w[:1].isupper():
            c = c[:1].upper() + c[1:]
        return c

    def text(self, s: str) -> str:
        s = unicodedata.normalize("NFC", s)
        # a quote-like glyph between two letters is the puso: make it ’ so the word stays whole
        s = re.sub(r"(?<=[^\W\d_])[”“\"`´‘](?=[^\W\d_])", "’", s)
        return WORD.sub(lambda m: self.word(m.group(0)), s)
