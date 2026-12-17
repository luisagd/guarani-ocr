"""Score Tesseract models on line-image sets: CER / WER and Guaraní nasal confusions.

usage: python bench/eval.py --set bench/ogp/lines [--set ...] MODEL [MODEL ...]
         [--json out.json] [--md out.md] [--hyp DIR] [-j 4]

MODEL is a path to a .traineddata file, optionally suffixed ':map' to fold the
look-alike glyphs that stock models use for Guaraní nasals (ï -> ĩ, ğ -> g̃, ...).
A set is a directory of *.png / *.tif line images, each with a sibling *.gt.txt.
Every line is run with --psm 7. Two scores are reported: 'strict', and
'folded' where ’ ‘ ʼ ꞌ ´ ` fold to ' and curly double quotes to ".
CER counts grapheme-ish units (base + combining marks, so g̃ is one unit).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from grnocr.glyphs import fix_glyphs

TRACKED = ["ã", "ẽ", "ĩ", "õ", "ũ", "ỹ", "g̃", "ñ", "ý"]
NASAL_LINE = ["ẽ", "ĩ", "ũ", "ỹ", "g̃"]
APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "ꞌ": "'", "´": "'", "`": "'", "“": '"', "”": '"'})


def norm(s: str, fold: bool = False) -> str:
    s = unicodedata.normalize("NFC", " ".join(s.split()))
    return s.translate(APOS) if fold else s


def units(s: str) -> list[str]:
    out: list[str] = []
    for c in s:
        if out and unicodedata.combining(c):
            out[-1] += c
        else:
            out.append(c)
    return out


def align(a: list[str], b: list[str]) -> tuple[int, list[tuple[str, str]]]:
    """Levenshtein distance and the aligned (ref, hyp) pairs; hyp '' means deleted."""
    n, m = len(a), len(b)
    d = [list(range(m + 1))] + [[i] + [0] * m for i in range(1, n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    pairs, i, j = [], n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            pairs.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i > 0 and d[i][j] == d[i - 1][j] + 1:
            pairs.append((a[i - 1], ""))
            i -= 1
        else:
            j -= 1
    return d[n][m], pairs[::-1]


def ocr(model: Path, imgs: list[Path], jobs: int) -> list[str]:
    """One tesseract process per chunk, each reading a list file, so the model loads once per chunk."""
    chunks = [imgs[k::jobs] for k in range(jobs)]
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    with tempfile.TemporaryDirectory() as td:
        def run(k: int) -> list[str]:
            if not chunks[k]:
                return []
            lst = Path(td) / f"{k}.txt"
            lst.write_text("".join(f"{p}\n" for p in chunks[k]))
            r = subprocess.run(["tesseract", str(lst), "-", "--tessdata-dir", str(model.parent),
                                "-l", model.name.removesuffix(".traineddata"), "--psm", "7"],
                               capture_output=True, text=True, env=env, check=True)
            return r.stdout.split("\f")

        with ThreadPoolExecutor(jobs) as ex:
            res = list(ex.map(run, range(jobs)))
    hyp = {p: t for k in range(jobs) for p, t in zip(chunks[k], res[k])}
    return [hyp.get(p, "") for p in imgs]


def score(refs: list[str], hyps: list[str], fold: bool) -> dict:
    ce = cn = we = wn = nle = nln = 0
    conf: dict[str, Counter] = defaultdict(Counter)
    for r, h in zip(refs, hyps):
        r, h = norm(r, fold), norm(h, fold)
        ru = units(r)
        dist, pairs = align(ru, units(h))
        ce, cn = ce + dist, cn + len(ru)
        we += align(r.split(), h.split())[0]
        wn += len(r.split())
        if any(x in r.lower() for x in NASAL_LINE):
            nle, nln = nle + dist, nln + len(ru)
        for a, b in pairs:
            if a.lower() in TRACKED:
                conf[a.lower()][b.lower() or "∅"] += 1
    pct = lambda x, n: round(100 * x / max(n, 1), 2)
    return {
        "cer": pct(ce, cn), "wer": pct(we, wn), "cer_nasal_lines": pct(nle, nln), "chars": cn, "words": wn,
        "confusion": {k: {"n": sum(conf[k].values()), "correct": conf[k][k], "top": conf[k].most_common(4)}
                      for k in TRACKED if conf[k]},
    }


def markdown(res: dict) -> str:
    out = []
    for s, models in res.items():
        out += [f"### {s}", "", "| model | CER | WER | CER nasal lines | strict CER | " + " | ".join(TRACKED) + " |",
                "|---" * (5 + len(TRACKED)) + "|"]
        for m, r in models.items():
            f, c = r["folded"], r["folded"]["confusion"]
            cells = [f"{c[k]['correct']}/{c[k]['n']}" if k in c else "–" for k in TRACKED]
            out.append(f"| {m} | {f['cer']:.2f} | {f['wer']:.2f} | {f['cer_nasal_lines']:.2f} | "
                       f"{r['strict']['cer']:.2f} | " + " | ".join(cells) + " |")
        out.append("")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("models", nargs="+")
    ap.add_argument("--set", action="append", required=True, dest="sets")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--md", type=Path)
    ap.add_argument("--hyp", type=Path, help="write per-line hypotheses as TSV here")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    a = ap.parse_args()

    res: dict = {}
    for sd in map(Path, a.sets):
        imgs = sorted(p for p in sd.iterdir() if p.suffix in (".png", ".tif"))
        if not imgs:
            sys.exit(f"{sd}: no line images")
        refs = [p.with_suffix(".gt.txt").read_text(encoding="utf-8").strip() for p in imgs]
        name = sd.parent.name if sd.name == "lines" else sd.name
        for spec in a.models:
            path, _, post = spec.partition(":")
            model = Path(path)
            label = model.name.removesuffix(".traineddata") + (f"+{post}" if post else "")
            if label in res.get(name, {}):
                label = f"{model.parent.name}/{label}"
            hyps = [unicodedata.normalize("NFC", h) for h in ocr(model, imgs, a.jobs)]
            if post == "map":
                hyps = [fix_glyphs(h) for h in hyps]
            r = {"strict": score(refs, hyps, False), "folded": score(refs, hyps, True)}
            res.setdefault(name, {})[label] = r
            print(f"{name:10s} {label:22s} CER {r['folded']['cer']:6.2f}  WER {r['folded']['wer']:6.2f}  "
                  f"strict CER {r['strict']['cer']:6.2f}", file=sys.stderr, flush=True)
            if a.hyp:
                a.hyp.mkdir(parents=True, exist_ok=True)
                (a.hyp / f"{name}_{label}.tsv").write_text(
                    "".join(f"{p.name}\t{x}\t{norm(y)}\n" for p, x, y in zip(imgs, refs, hyps)), encoding="utf-8")
    md = markdown(res)
    print(md)
    if a.json:
        a.json.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.md:
        a.md.write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
