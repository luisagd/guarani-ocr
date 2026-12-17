"""Download pinned third-party inputs and check their sha256.

usage: python train/fetch.py fonts|start-model|dict [DEST]

  fonts        train/fonts.txt                        -> data/fonts/
  start-model  tessdata_best script/Vietnamese        -> data/tessdata/
  dict         LibreOffice gug hunspell (.dic, .aff)  -> data/gug/

Files are written only after their hash matches. Archives are cached in data/cache/
and only the named member is read from them, never extracted as a whole.
"""

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

TESSDATA_BEST = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec"
DICTIONARIES = "https://raw.githubusercontent.com/LibreOffice/dictionaries/79195b017e6d70151337856c59e7d13d311d6630"

START_MODEL = [
    ("Vietnamese.traineddata", "763c04c791888e912efa4a23b55f795baf371bd953697535b1dc9935045c8fd5",
     f"{TESSDATA_BEST}/script/Vietnamese.traineddata"),
]
DICT = [
    ("gug.dic", "b5fb898868ac74813b2cc157c01b10769c250806447bf120964269f5c74d2b00", f"{DICTIONARIES}/gug/gug.dic"),
    ("gug.aff", "0efffa1630f5f6c2b018361131ea542874b410da5d6ac914f74c2fbaf7e4a8ff", f"{DICTIONARIES}/gug/gug.aff"),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "guarani-ocr-fetch"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def cached(url: str) -> bytes:
    path = DATA / "cache" / url.rsplit("/", 1)[-1]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(download(url))
    return path.read_bytes()


def fetch(name: str, digest: str, url: str, dest: Path) -> None:
    out = dest / name
    if out.exists() and sha256(out.read_bytes()) == digest:
        return
    if "#" in url:
        archive, member = url.split("#", 1)
        with tarfile.open(fileobj=io.BytesIO(cached(archive))) as tar:
            f = tar.extractfile(member)
            if f is None:
                raise SystemExit(f"{member}: not a file in {archive}")
            data = f.read()
    else:
        data = download(url)
    if sha256(data) != digest:
        raise SystemExit(f"{name}: sha256 mismatch ({sha256(data)}), expected {digest}")
    dest.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"{name}  ok")


def read_fonts(path: Path = ROOT / "train" / "fonts.txt") -> list[tuple[str, str, str, str]]:
    """(text2image name, file, sha256, url) for every font in fonts.txt."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, file, digest, url = (x.strip() for x in line.split("|"))
            rows.append((name, file, digest, url))
    return rows


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "fonts":
        dest = Path(sys.argv[2]) if len(sys.argv) > 2 else DATA / "fonts"
        for _, file, digest, url in read_fonts():
            fetch(file, digest, url, dest)
    elif what == "start-model":
        for row in START_MODEL:
            fetch(*row, Path(sys.argv[2]) if len(sys.argv) > 2 else DATA / "tessdata")
    elif what == "dict":
        for row in DICT:
            fetch(*row, Path(sys.argv[2]) if len(sys.argv) > 2 else DATA / "gug")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
