"""grnocr: OCR Guaraní (and Spanish) PDFs or images with Tesseract and the grn model."""

import argparse
import html
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

from . import __version__
from .glyphs import fix_glyphs
from .postcorrect import Corrector

EXT = {"txt": ".txt", "hocr": ".hocr", "tsv": ".tsv"}
HOCR_WORD = re.compile(r"(<span class='ocrx_word'[^>]*>)(.*?)(</span>)", re.S)


def pdf_pages(pdf: Path, dpi: int, tmp: Path) -> Iterator[Path]:
    """Rasterise a PDF one page at a time (grayscale PNG)."""
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    n = int(next(ln.split()[-1] for ln in info.splitlines() if ln.startswith("Pages:")))
    for p in range(1, n + 1):
        out = tmp / f"p{p:04d}"
        subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", str(dpi), "-gray", "-png", "-singlefile",
                        str(pdf), str(out)], check=True)
        yield out.with_suffix(".png")


def tesseract(image: Path, model: Path, fmt: str, psm: int) -> str:
    cmd = ["tesseract", str(image), "stdout", "--tessdata-dir", str(model.parent), "-l", model.stem,
           "--psm", str(psm)]
    if fmt != "txt":
        # -c instead of the hocr/tsv config files, which live in the system tessdata dir
        cmd += ["-c", f"tessedit_create_{fmt}=1", "-c", "tessedit_create_txt=0"]
    r = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    if r.returncode:
        sys.exit(f"tesseract failed on {image}:\n{r.stderr.strip()}")
    return r.stdout


def apply(fix: Callable[[str], str], out: str, fmt: str) -> str:
    """Run a text fix over the recognised words only, never over markup or numbers."""
    if fmt == "txt":
        return fix(out)
    if fmt == "hocr":
        return HOCR_WORD.sub(lambda m: m[1] + html.escape(fix(html.unescape(m[2]))) + m[3], out)
    rows = []
    for row in out.split("\n"):
        cols = row.split("\t")
        if len(cols) == 12 and cols[0] != "level":
            cols[11] = fix(cols[11])
        rows.append("\t".join(cols))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="grnocr", description=__doc__)
    ap.add_argument("inputs", nargs="+", type=Path, help="PDF or image files")
    ap.add_argument("-o", "--out", type=Path, help="output directory (default: stdout)")
    ap.add_argument("-f", "--format", choices=EXT, default="txt")
    ap.add_argument("-m", "--model", type=Path,
                    default=Path(os.environ.get("GRNOCR_MODEL", "models/grn.traineddata")),
                    help="traineddata file (default: $GRNOCR_MODEL or models/grn.traineddata)")
    ap.add_argument("--psm", type=int, default=3, help="tesseract page segmentation mode (default 3)")
    ap.add_argument("--dpi", type=int, default=300, help="PDF rasterisation resolution (default 300)")
    ap.add_argument("--fix-glyphs", action="store_true", help="map ï→ĩ, ÿ→ỹ, ğ→g̃ ... (for stock models)")
    ap.add_argument("--postcorrect", action="store_true", help="diacritic-only correction against a wordlist")
    ap.add_argument("--dict", type=Path, action="append",
                    help="wordlist(s) for --postcorrect (default: data/gug/gug.dic)")
    ap.add_argument("--version", action="version", version=f"grnocr {__version__}")
    a = ap.parse_args(argv)

    if not a.model.is_file():
        ap.error(f"model not found: {a.model} (run `make model` or pass --model)")
    fixes: list[Callable[[str], str]] = []
    if a.fix_glyphs:
        fixes.append(fix_glyphs)
    if a.postcorrect:
        dicts = a.dict or [Path("data/gug/gug.dic")]
        missing = [str(d) for d in dicts if not d.is_file()]
        if missing:
            ap.error(f"wordlist not found: {', '.join(missing)} (run `make dict`, or pass --dict)")
        fixes.append(Corrector(*dicts).text)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)

    for src in a.inputs:
        with tempfile.TemporaryDirectory(prefix="grnocr-") as td:
            is_pdf = src.suffix.lower() == ".pdf"
            pages = pdf_pages(src, a.dpi, Path(td)) if is_pdf else iter([src])
            for i, page in enumerate(pages, 1):
                out = tesseract(page, a.model, a.format, a.psm)
                for fix in fixes:
                    out = apply(fix, out, a.format)
                if a.out:
                    name = f"{src.stem}-p{i:03d}" if is_pdf else src.stem
                    (a.out / name).with_suffix(EXT[a.format]).write_text(out, encoding="utf-8")
                    print(f"{src}: page {i}", file=sys.stderr)
                else:
                    sys.stdout.write(out)
                    sys.stdout.flush()


if __name__ == "__main__":
    main()
