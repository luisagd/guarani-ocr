"""Build OCR training and eval text from the pinned open sources in sources.toml.

Writes corpus/out/train.txt and corpus/out/eval.txt (one line per image).
Documents are split into train/eval by a seeded hash of their id, so no eval document
contributes a line to train. Output is deterministic for a given sources.toml.

usage: python -I corpus/build.py [--local FILE ...]
  --local  files to reuse instead of downloading when their sha256 matches a pin
"""

import argparse
import csv
import hashlib
import math
import random
import re
import sys
import tomllib
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from extract import ley_docs, mozilla_docs, wiki_docs  # noqa: E402
from fetch import fetch_file, fetch_git  # noqa: E402

GT = "g\u0303"
ALLOWED = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "áéíóúýÁÉÍÓÚÝñÑüÜãẽĩõũỹÃẼĨÕŨỸ"
    " .,;:¿?¡!()[]\"'’‘“”«»-–—/%$&#@+=*_°ºª…·ꞌ\u0303"
)
RARE = re.compile("[ẽĩũỹẼĨŨỸýÝ]|[gG]\u0303|(?<=\\w)['’ꞌ](?=\\w)")
NOT_GN = set("el la los las de del que en y por para con una un es se su al como más fue the of and in is".split())
WORD = re.compile(r"[^\W\d_]+(?:\u0303[^\W\d_]*)*")


def norm(s: str, lang: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\(\s*[,;:]?\s*\)|\[\s*\]", "", s)  # left behind by removed templates
    s = re.sub(r"\s+([,;:.])(?=\s|$)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    if lang == "gn":  # g with tilde written with stand-in letters
        s = s.replace("ĝ", GT).replace("ğ", GT).replace("Ĝ", "G\u0303").replace("Ğ", "G\u0303")
    return s


def doc_hash(seed: int, doc_id: str) -> float:
    h = hashlib.sha256(f"{seed}:{doc_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def chunks(s: str, lo: int, hi: int, rng: random.Random):
    """Split s at word boundaries into pieces of lo..hi chars (varying maximum length)."""
    cur, cap = "", rng.randint(max(lo + 15, 40), hi)
    for w in s.split(" "):
        if cur and len(cur) + 1 + len(w) > cap:
            if len(cur) >= lo:
                yield cur
            cur, cap = w, rng.randint(max(lo + 15, 40), hi)
        else:
            cur = f"{cur} {w}" if cur else w
    if lo <= len(cur) <= hi:
        yield cur


def key(s: str) -> str:
    return " ".join(w.lower() for w in WORD.findall(unicodedata.normalize("NFD", s).replace("\u0303", "")))


class Decontam:
    """Drop lines that share a 5-word shingle with (or equal) a held-out sentence."""

    def __init__(self, csv_path: Path, splits: list[str]) -> None:
        self.full: set[str] = set()
        self.shingles: set[tuple[str, ...]] = set()
        with open(csv_path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["split"].strip() in splits:
                    for t in (r["gn"], r["es"]):
                        w = key(t).split()
                        self.full.add(" ".join(w))
                        self.shingles.update(zip(*(w[i:] for i in range(5))))

    def hit(self, line: str) -> bool:
        w = key(line).split()
        if len(w) < 5:
            return " ".join(w) in self.full
        return any(g in self.shingles for g in zip(*(w[i:] for i in range(5))))


def looks_not_gn(s: str) -> bool:
    w = key(s).split()
    return not w or sum(x in NOT_GN for x in w) / len(w) > 0.2


def documents(cfg: dict, dl: Path, local: list[Path]):
    lo = cfg["build"]["min_chars"]
    for src in cfg["source"]:
        d = dl / src["name"]
        if src["kind"] == "git":
            yield from mozilla_docs(fetch_git(src, d), src["name"], src["paths"], lo)
            continue
        path = fetch_file(src, d / src["url"].rsplit("/", 1)[-1], local)
        if src["kind"] == "wikidump":
            yield from wiki_docs(path, src["name"], src["lang"])
        elif src["kind"] == "html":
            yield from ley_docs(path, src["name"], src["lang"], src["doc"])


def gov_lines(n: int, rng: random.Random) -> list[str]:
    """Government-document strings: URLs, laws, dates, amounts, phones, numbered items."""
    org = ["MEC", "SPL", "STP", "MITIC", "SENAC", "SFP", "MSPBS", "INE", "ANDE", "DNIT"]
    dom = ["mec", "spl", "stp", "mitic", "hacienda", "ine", "datos", "presidencia", "senado", "bacn"]
    words = ["Ministerio", "Secretaría", "Dirección", "Decreto", "Resolución", "Plan", "Programa", "Estado",
             "Tetã", "Motenondeha", "Sãmbyhyha", "tembiapo", "marandu", "ñemoñepyrũ", "Pokatuenda", "Akytã",
             "mba’apohára", "tekombo’e", "Tetãygua", "ñe’ẽ", "Léi", "jehai", "Ñembyaty"]
    months_es = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
    months_gn = ("Jasyteĩ Jasykõi Jasyapy Jasyrundy Jasypo Jasypoteĩ Jasypokõi Jasypoapy "
                 "Jasyporundy Jasypa Jasypateĩ Jasypakõi").split()
    r, c = rng.randrange, rng.choice
    out = []
    for _ in range(n):
        k = r(10)
        if k == 0:
            out.append(f"https://www.{c(dom)}.gov.py/{c(['ley', 'portal', 'datos', 'docs', 'normativas'])}/{r(100, 99999)}")
        elif k == 1:
            out.append(f"Ley N° {r(100, 7400)}/{r(1990, 2027)} ({c(words)} {c(words)}), Art. {r(1, 90)}º")
        elif k == 2:
            out.append(f"{r(1, 29):02d}/{r(1, 13):02d}/{r(2010, 2027)} – {c(words)} {r(1, 99)}.{r(1, 9)} ({c(org)})")
        elif k == 3:
            out.append(f"Gs. {r(1, 999)}.{r(0, 1000):03d}.{r(0, 1000):03d} ({r(1, 100)}%) – {c(words)} {c(words)}")
        elif k == 4:
            out.append(f"{r(1, 15)}. {c(words)} {c(words)}: {c(words)}, {c(words)} ha {c(words)}.")
        elif k == 5:
            out.append(f"Asunción, {r(1, 29)} de {c(months_es)} de {r(2010, 2027)}. Resolución N° {r(1, 3000)}/{r(2010, 2027)}")
        elif k == 6:
            out.append(f"Paraguái, {c(months_gn)} {r(1, 29)}, {r(2010, 2027)} – Decreto N° {r(1, 9999)}")
        elif k == 7:
            out.append(f"Tel.: (021) {r(200, 999)}-{r(1000, 9999)} | {c(['info', 'consultas', 'prensa'])}@{c(dom)}.gov.py")
        elif k == 8:
            out.append(f"Compromiso {r(1, 40)} – {c(words)} [{c(org)}] p. {r(1, 300)}; inc. {c('abcdef')})")
        else:
            out.append(f"Expediente N° {r(1000, 99999)}-{r(2010, 2027)} (Mesa de Entrada, {c(org)}) – fs. {r(1, 400)}")
    return out


def gtilde_vocab(lines: list[str], min_count: int) -> dict[str, str]:
    """Words spelled with g̃ in the sources, keyed by their plain-g spelling (if also attested)."""
    words = Counter(w for s in lines for w in WORD.findall(s))
    return {w.replace("\u0303", ""): w for w, n in words.items()
            if GT in w.lower() and len(w) >= 4 and n >= min_count and w.replace("\u0303", "") in words}


def add_gtilde(sel: list[str], pool: list[str], vocab: dict[str, str], target: float, rng: random.Random) -> list[str]:
    """Add variants of pool lines with attested plain-g words respelled with g̃ until target share."""
    have = sum(GT in s.lower() for s in sel)
    need = math.ceil((target * len(sel) - have) / (1 - target))
    if need <= 0 or not vocab:
        return []
    pat = re.compile(r"\b(" + "|".join(sorted(map(re.escape, vocab), key=len, reverse=True)) + r")\b")
    out = []
    cand = [s for s in pool if GT not in s and pat.search(s)]
    rng.shuffle(cand)
    for s in cand[:need]:
        out.append(pat.sub(lambda m: vocab[m.group(1)], s))
    return out


def vary_puso(s: str) -> str:
    """Use ' or ’ for the in-word puso, chosen by line hash, so both glyphs are learned."""
    if not re.search(r"(?<=\w)['’](?=\w)", s):
        return s
    mark = "’" if hashlib.sha256(s.encode()).digest()[0] < 128 else "'"
    return re.sub(r"(?<=\w)['’](?=\w)", mark, s)


def select(cands: dict[str, dict[str, str]], quota: dict, b: dict, vocab: dict[str, str], rng: random.Random):
    gn = sorted(cands["gn"])
    rng.shuffle(gn)
    rare = [s for s in gn if RARE.search(s)]
    plain = [s for s in gn if not RARE.search(s)]
    sel_gn = rare[: quota["gn_special"]] + plain[: quota["gn_plain"]]
    sel_gn += add_gtilde(sel_gn, gn, vocab, b["gtilde_target"], rng)
    sel_gn = [vary_puso(s) for s in sel_gn]
    es = sorted(cands["es"])
    rng.shuffle(es)
    return {"gn": sel_gn, "es": es[: quota["es"]], "gov": gov_lines(quota["gov"], rng)}


def stats(name: str, parts: dict[str, list[str]]) -> None:
    print(f"\n{name}: " + ", ".join(f"{k} {len(v)}" for k, v in parts.items()))
    gn = parts["gn"]
    text = "\n".join(x for v in parts.values() for x in v)
    c = Counter(text.lower())
    print(f"  chars {len(text)}; gn lines with g̃ {sum(GT in s.lower() for s in gn)} "
          f"({100 * sum(GT in s.lower() for s in gn) / max(1, len(gn)):.1f}%), "
          f"with ẽĩũỹ {sum(bool(re.search('[ẽĩũỹ]', s.lower())) for s in gn)}")
    print("  " + "  ".join(f"{ch}:{c[ch]}" for ch in "ãẽĩõũỹñý'’ꞌ") + f"  g̃:{text.lower().count(GT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--local", nargs="*", type=Path, default=[])
    ap.add_argument("--out", type=Path, default=HERE / "out")
    args = ap.parse_args()
    cfg = tomllib.loads((HERE / "sources.toml").read_text(encoding="utf-8"))
    b, dl = cfg["build"], HERE / "dl"
    dc = cfg["decontam"]
    decon = Decontam(fetch_file(dc, dl / dc["name"] / dc["url"].rsplit("/", 1)[-1], args.local), dc["splits"])

    cands = {s: {"gn": {}, "es": {}} for s in ("train", "eval")}
    seen: set[str] = set()
    drop = Counter()
    for doc_id, lang, paras in documents(cfg, dl, args.local):
        split = "eval" if doc_hash(b["seed"], doc_id) < b["eval_fraction"] else "train"
        rng = random.Random(f"{b['seed']}:{doc_id}:{lang}")
        for p in paras:
            for line in chunks(norm(p, lang), b["min_chars"], b["max_chars"], rng):
                if not set(line) <= ALLOWED:
                    drop["charset"] += 1
                elif lang == "gn" and doc_id.startswith("gnwiki:") and looks_not_gn(line):
                    drop["not gn"] += 1
                elif decon.hit(line):
                    drop[f"held-out overlap ({doc_id.split(':')[0]})"] += 1
                elif line not in seen:  # first occurrence wins, so no line is in both splits
                    seen.add(line)
                    cands[split][lang][line] = doc_id
    print("candidates:", {s: {k: len(v) for k, v in c.items()} for s, c in cands.items()}, "dropped:", dict(drop))
    src = Counter(d.split(":")[0] for c in cands.values() for d in c["gn"].values())
    print("gn candidates by source:", dict(src))

    vocab = gtilde_vocab(list(cands["train"]["gn"]) + list(cands["eval"]["gn"]), b["gtilde_min_count"])
    print(f"g̃ words used for respelling ({len(vocab)}):", " ".join(sorted(vocab.values())[:40]))

    args.out.mkdir(parents=True, exist_ok=True)
    for split in ("train", "eval"):
        rng = random.Random(f"{b['seed']}:{split}")
        parts = select(cands[split], b[split], b, vocab, rng)
        lines = [x for v in parts.values() for x in v]
        rng.shuffle(lines)
        (args.out / f"{split}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        stats(split, parts)
    print(f"\nwrote {args.out}/train.txt and eval.txt")


if __name__ == "__main__":
    main()
