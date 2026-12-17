"""Render text lines to single-line training images (.tif + .gt.txt) with text2image.

usage: python train/render.py LINES_TXT OUT_DIR [N_MAX]

Each line is drawn once in a font from train/fonts.txt, at a random size and
exposure, with text2image's default light degradation, then trimmed to the
text with a white border. A line is never given a font that lacks one of its
characters (text2image would drop the glyph silently). Set JOBS to change the
number of parallel renders.
"""

import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
FONTS_DIR = ROOT / "data" / "fonts-render"  # data/fonts after train/patch_fonts.py
SEED = 20261217

sys.path.insert(0, str(ROOT / "train"))
from fetch import read_fonts  # noqa: E402


def render(job: tuple[int, str, str, int, int, Path]) -> bool:
    i, text, font, pt, exposure, out = job
    base = out / f"l{i:06d}"
    if base.with_suffix(".tif").exists():
        return True
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        txt = Path(td) / "t.txt"
        txt.write_text(text + "\n", encoding="utf-8")
        cmd = ["text2image", f"--fonts_dir={FONTS_DIR}", f"--fontconfig_tmpdir={td}", f"--font={font}",
               f"--text={txt}", f"--outputbase={td}/o", "--resolution=300", f"--ptsize={pt}",
               "--xsize=4200", "--ysize=400", "--margin=40", f"--exposure={exposure}",
               "--strip_unrenderable_words=false", "--leading=12", "--char_spacing=0.0"]
        tif = Path(td) / "o.tif"
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode or not tif.exists():
            print(f"l{i:06d}: text2image failed: {r.stderr.strip()[-200:]}", file=sys.stderr)
            return False
        im = Image.open(tif)
        box = ImageOps.invert(im.convert("L")).getbbox()
        if box is None:
            print(f"l{i:06d}: empty image", file=sys.stderr)
            return False
        ImageOps.expand(im.crop(box), border=12, fill=255).save(f"{base}.tif")
    base.with_suffix(".gt.txt").write_text(text + "\n", encoding="utf-8")
    return True


def coverage(file: str) -> set[int]:
    with TTFont(FONTS_DIR / file, lazy=True) as f:
        return set(f.getBestCmap())


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    nmax = int(sys.argv[3]) if len(sys.argv) > 3 else None
    fonts = [(name, coverage(file)) for name, file, *_ in read_fonts()]
    rng = random.Random(SEED)
    lines = [s for s in src.read_text(encoding="utf-8").splitlines() if s.strip()][:nmax]
    jobs, moved, skipped = [], 0, 0
    for i, text in enumerate(lines):
        font, cmap = rng.choice(fonts)
        pt, exposure = rng.choice([10, 11, 12, 12, 14]), rng.choice([-1, 0, 0, 0, 1])
        need = {ord(c) for c in text if not c.isspace()}
        if not need <= cmap:
            # first font that covers the line; does not touch rng, so other lines keep their font
            font = next((n for n, cm in fonts if need <= cm), None)
            if font is None:
                skipped += 1
                continue
            moved += 1
        jobs.append((i, text, font, pt, exposure, out))
    if moved or skipped:
        print(f"{moved} lines moved to a font that covers them, {skipped} skipped (no font covers them)")
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        ok = sum(ex.map(render, jobs))
    print(f"rendered {ok}/{len(jobs)} -> {out}" + (f", {len(jobs) - ok} failed" if ok < len(jobs) else ""))


if __name__ == "__main__":
    main()
