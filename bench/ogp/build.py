"""Real-line benchmark from the Paraguay OGP National Action Plan 2016-2018 (Guaraní).

usage:
  python bench/ogp/build.py fetch               download the PDF into bench/ogp/.cache and check its sha256
  python bench/ogp/build.py verify              re-render, re-crop every manifest line, compare pixels
  python bench/ogp/build.py propose PAGE OUT    write candidate line crops of one page (for transcription;
                                                needs script/Latin.traineddata under $TESSDATA_PREFIX)

Pages are rendered with pdftoppm at 300 dpi, 8-bit gray. A line image is the page
crop x0,y0,x1,y1 (pixels at 300 dpi) plus a 10 px white border. Ground truth lives
next to each image as NAME.gt.txt (NFC, one line).
"""

import csv
import hashlib
import io
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

HERE = Path(__file__).resolve().parent
LINES = HERE / "lines"
MANIFEST = HERE / "manifest.tsv"
CACHE = HERE / ".cache"
URL = "https://www.opengovpartnership.org/wp-content/uploads/2017/04/Paraguay_NAP_2016-2018_Guarani.pdf"
PDF_SHA256 = "994d06b0bcf9420bd0d534d92dd2585577119e0ea6e8588148c881ee4adabe5b"
DPI = 300
BORDER = 10


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch() -> Path:
    pdf = CACHE / "ogp_nap_gn.pdf"
    if not pdf.exists():
        CACHE.mkdir(exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": "guarani-ocr-bench"})
        data = urllib.request.urlopen(req, timeout=60).read()
        if sha256(data) != PDF_SHA256:
            sys.exit(f"sha256 mismatch for {URL}")
        pdf.write_bytes(data)
    elif sha256(pdf.read_bytes()) != PDF_SHA256:
        sys.exit(f"{pdf}: sha256 mismatch, delete it and fetch again")
    return pdf


def render(pdf: Path, page: int) -> Image.Image:
    png = subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(DPI), "-gray", "-png",
                          "-singlefile", str(pdf)], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("L")


def crop(page: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    return ImageOps.expand(page.crop(box), border=BORDER, fill=255)


def read_manifest() -> list[dict]:
    with MANIFEST.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def verify() -> None:
    pdf, rows, bad, pages = fetch(), read_manifest(), 0, {}
    for r in rows:
        p = int(r["page"])
        if p not in pages:
            pages = {p: render(pdf, p)}
        img = crop(pages[p], tuple(int(r[k]) for k in ("x0", "y0", "x1", "y1")))
        png = LINES / f"{r['id']}.png"
        stored = Image.open(png).convert("L")
        same = stored.size == img.size and ImageChops.difference(stored, img).getbbox() is None
        if not same or sha256(png.read_bytes()) != r["sha256"]:
            print(f"MISMATCH {r['id']}")
            bad += 1
    print(f"{len(rows) - bad}/{len(rows)} lines match")
    sys.exit(1 if bad else 0)


def propose(page_no: int, out: Path) -> None:
    """Candidate crops from Tesseract's own line boxes (level 4 of the tsv output)."""
    out.mkdir(parents=True, exist_ok=True)
    page = render(fetch(), page_no)
    with tempfile.TemporaryDirectory() as td:
        pp = Path(td) / "page.png"
        page.save(pp)
        tsv = subprocess.run(["tesseract", str(pp), "-", "-l", "Latin", "--psm", "3", "tsv"],
                             capture_output=True, text=True, check=True).stdout
    k = 0
    for row in tsv.splitlines()[1:]:
        c = row.split("\t")
        if c[0] != "4":
            continue
        x, y, w, h = (int(v) for v in c[6:10])
        if h < 20 or w < 100:
            continue
        box = (max(0, x - 8), max(0, y - 8), x + w + 8, y + h + 8)
        name = f"p{page_no:03d}_c{k:03d}"
        crop(page, box).save(out / f"{name}.png")
        print(name, *box, sep="\t")
        k += 1


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        print(fetch())
    elif cmd == "verify":
        verify()
    elif cmd == "propose" and len(sys.argv) == 4:
        propose(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
