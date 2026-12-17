"""Render eval text as line images in held-out fonts (Caladea, Caladea Bold, DejaVu Serif).

usage: python bench/synth/render.py [EVAL_TXT] [OUT_DIR] [-j 4]
  defaults: corpus/out/eval.txt -> bench/synth/lines/

Fonts listed in bench/synth/fonts.txt are fetched (sha256-checked) into
data/fonts-heldout/. Each line gets one font, size and exposure from a fixed
seed, is rendered by text2image at 300 dpi, trimmed and saved as NNNNNN.png with
NNNNNN.gt.txt and NNNNNN.font. Output is deterministic for a given text2image.
"""

import argparse
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "train"))
from fetch import fetch, read_fonts  # noqa: E402

FONTS = ROOT / "data" / "fonts-heldout"
SEED = 20261217


def render(job: tuple[int, str, str, int, int, Path]) -> bool:
    i, text, font, pt, exposure, out = job
    base = out / f"{i:06d}"
    if base.with_suffix(".png").exists():
        return True
    with tempfile.TemporaryDirectory() as td:
        t = Path(td) / "t.txt"
        t.write_text(text + "\n", encoding="utf-8")
        r = subprocess.run(["text2image", f"--fonts_dir={FONTS}", f"--fontconfig_tmpdir={td}", f"--font={font}",
                            f"--text={t}", f"--outputbase={td}/o", "--resolution=300", f"--ptsize={pt}",
                            "--xsize=4200", "--ysize=400", "--margin=40", f"--exposure={exposure}",
                            "--strip_unrenderable_words=false", "--leading=12", "--char_spacing=0.0"],
                           capture_output=True, text=True)
        tif = Path(td) / "o.tif"
        if r.returncode or not tif.exists():
            print(f"{i}: text2image failed: {r.stderr.strip()[-200:]}", file=sys.stderr)
            return False
        im = Image.open(tif).convert("L")
        box = ImageOps.invert(im).getbbox()
        if box is None:
            return False
        ImageOps.expand(im.crop(box), border=12, fill=255).save(base.with_suffix(".png"))
    base.with_suffix(".gt.txt").write_text(text + "\n", encoding="utf-8")
    base.with_suffix(".font").write_text(font + "\n", encoding="utf-8")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("text", nargs="?", type=Path, default=ROOT / "corpus" / "out" / "eval.txt")
    ap.add_argument("out", nargs="?", type=Path, default=ROOT / "bench" / "synth" / "lines")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    a = ap.parse_args()
    if not a.text.exists():
        sys.exit(f"{a.text} not found: build it with `make corpus` first")

    fonts = read_fonts(Path(__file__).with_name("fonts.txt"))
    for _, file, digest, url in fonts:
        fetch(file, digest, url, FONTS)
    names = [f[0] for f in fonts]

    a.out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    lines = [s.strip() for s in a.text.read_text(encoding="utf-8").splitlines() if s.strip()]
    jobs = []
    for i, s in enumerate(lines):
        font = rng.choice(names)
        while "\ua78c" in s and font.startswith("Caladea"):  # Caladea has no saltillo glyph
            font = rng.choice(names)
        jobs.append((i, s, font, rng.choice([10, 11, 12, 12, 14]), rng.choice([-1, 0, 0, 0, 1]), a.out))
    with ThreadPoolExecutor(a.jobs) as ex:
        ok = sum(ex.map(render, jobs))
    print(f"rendered {ok}/{len(jobs)} -> {a.out}")


if __name__ == "__main__":
    main()
