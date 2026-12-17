"""Turn raw source files into documents: (doc_id, lang, [paragraph, ...])."""

import bz2
import html
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path

Doc = tuple[str, str, list[str]]

# --- Wikipedia dump -----------------------------------------------------------------

COMMENT = re.compile(r"<!--.*?-->", re.S)
REF = re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
LINK = re.compile(r"\[\[([^\[\]]*)\]\]")
EXTLINK = re.compile(r"\[(?:https?:)?//[^\s\]]+\s*([^\]]*)\]")
TAG = re.compile(r"<[^>]+>")
BOLD = re.compile(r"'{2,}")


def _link(m: re.Match) -> str:
    target, _, label = m.group(1).partition("|")
    if ":" in target.lstrip(":"):  # File:, Ta'ãnga:, Category:, interwiki ...
        return ""
    return (label or target).split("|")[-1]


def clean_wikitext(text: str) -> list[str]:
    t = COMMENT.sub("", text)
    t = REF.sub("", t)
    for _ in range(10):
        t, n = TEMPLATE.subn("", t)
        if not n:
            break
    for _ in range(5):
        t, n = LINK.subn(_link, t)
        if not n:
            break
    t = EXTLINK.sub(r"\1", t)
    t = BOLD.sub("", t)
    t = html.unescape(TAG.sub("", t))
    paras, in_table = [], 0
    for line in t.split("\n"):
        s = line.strip()
        if s.startswith("{|"):
            in_table += 1
        elif s.startswith("|}"):
            in_table = max(0, in_table - 1)
            continue
        if in_table or not s or s[0] in "=|!{}_" or s.startswith("__"):
            continue
        s = re.sub(r"^[*#:;]+\s*", "", s)
        if s:
            paras.append(s)
    return paras


def wiki_docs(path: Path, name: str, lang: str) -> Iterator[Doc]:
    with bz2.open(path, "rb") as f:
        for _, el in ET.iterparse(f):
            if not el.tag.endswith("}page"):
                continue
            ns = el.findtext("{*}ns")
            title = el.findtext("{*}title") or ""
            text = el.findtext("{*}revision/{*}text") or ""
            if ns == "0" and el.find("{*}redirect") is None and not text.lstrip().lower().startswith("#"):
                yield f"{name}:{title}", lang, clean_wikitext(text)
            el.clear()


# --- Mozilla l10n (.ftl / .properties) ----------------------------------------------

SKIP_ATTR = re.compile(r"(accesskey|commandkey|keycode|style|width|height|key)$", re.I)
FTL_MSG = re.compile(r"^(-?[A-Za-z][\w-]*)\s*=\s*(.*)$")
FTL_ATTR = re.compile(r"^\s+\.([\w-]+)\s*=\s*(.*)$")
TERM_REF = re.compile(r"\{\s*(-[\w-]+)\s*\}")
PRINTF = re.compile(r"%(\d\$)?[SsDdFf]|#\d|\\")


def parse_ftl(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    cur = None
    for line in text.split("\n"):
        if not line.strip() or line.startswith("#"):
            cur = None
            continue
        if m := FTL_MSG.match(line):
            cur = m.group(1)
            out[cur] = m.group(2).strip()
        elif m := FTL_ATTR.match(line):
            if cur is not None:
                base = cur.split(".")[0]
                cur = f"{base}.{m.group(1)}"
                out[cur] = m.group(2).strip()
        elif cur is not None and line[:1].isspace():
            out[cur] = (out[cur] + " " + line.strip()).strip()
    return out


def parse_properties(text: str) -> dict[str, str]:
    out = {}
    for line in text.split("\n"):
        s = line.strip()
        if not s or s[0] in "#!" or "=" not in s:
            continue
        k, _, v = s.partition("=")
        out[k.strip()] = v.strip()
    return out


def _clean_ui(value: str, terms: dict[str, str]) -> str | None:
    v = TERM_REF.sub(lambda m: terms.get(m.group(1), m.group(0)), value)
    if "{" in v or "}" in v or PRINTF.search(v):
        return None
    v = html.unescape(TAG.sub("", v)).strip()
    return v or None


def _join_short(values: list[str], min_chars: int) -> list[str]:
    """Keep long strings as paragraphs; join runs of short UI strings with ', '."""
    out, run = [], []
    for v in values:
        if len(v) >= min_chars:
            out.append(v)
            continue
        run.append(v.rstrip(".:"))
        if len(", ".join(run)) >= min_chars:
            out.append(", ".join(run))
            run = []
    return out


def mozilla_docs(root: Path, name: str, paths: dict[str, str], min_chars: int) -> Iterator[Doc]:
    tables: dict[str, dict[str, dict[str, str]]] = {}
    for lang, sub in paths.items():
        base = root / sub
        tables[lang] = {}
        for f in sorted(base.rglob("*")):
            if f.suffix == ".ftl":
                tables[lang][str(f.relative_to(base))] = parse_ftl(f.read_text(encoding="utf-8"))
            elif f.suffix == ".properties":
                tables[lang][str(f.relative_to(base))] = parse_properties(f.read_text(encoding="utf-8"))
    for lang, files in tables.items():
        terms = {k: v for msgs in files.values() for k, v in msgs.items() if k.startswith("-") and "{" not in v}
        other = tables["es" if lang == "gn" else "gn"]
        for rel, msgs in files.items():
            vals = []
            for k, v in msgs.items():
                if k.startswith("-") or SKIP_ATTR.search(k):
                    continue
                v2 = _clean_ui(v, terms)
                if not v2:
                    continue
                if lang == "gn" and other.get(rel, {}).get(k) == v:
                    continue  # untranslated: same as the Spanish string
                vals.append(v2)
            yield f"{name}:{rel}", lang, _join_short(vals, min_chars)


# --- Ley 4251 (guaraniayvu.org) -----------------------------------------------------


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.lines += [s.strip() for s in data.split("\n") if s.strip()]


ARTICLE = re.compile(r"^(?:Art\.|Akytã)\s*(\d+)")


def ley_docs(path: Path, name: str, lang: str, doc: str) -> Iterator[Doc]:
    p = _Text()
    p.feed(path.read_text(encoding="utf-8"))
    lines = p.lines
    first = next(i for i, s in enumerate(lines) if ARTICLE.match(s))
    start = max(i for i in range(first) if lines[i] == "Ley de Lenguas") + 1
    end = max(i for i, s in enumerate(lines) if s == "Guarani Ayvu")
    arts: dict[int, list[str]] = {}
    n = 0
    for s in lines[start:end]:
        if m := ARTICLE.match(s):
            n = int(m.group(1))
        arts.setdefault(n, []).append(s)
    for n, paras in arts.items():
        yield f"{doc}:art{n}", lang, paras
