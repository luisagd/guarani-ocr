"""Download pinned sources and verify them by sha256 (files) or commit (git)."""

import hashlib
import shutil
import subprocess
import urllib.request
from pathlib import Path

UA = "guarani-ocr-corpus/0.1"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch_file(src: dict, dest: Path, local: list[Path]) -> Path:
    """Return a verified copy of src["url"] at dest, reusing a matching local file if given."""
    if dest.exists() and sha256(dest) == src["sha256"]:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for p in local:
        if p.is_file() and sha256(p) == src["sha256"]:
            shutil.copyfile(p, dest)
            print(f"  {dest.name}: from local cache {p}")
            return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    for url in [src["url"], *src.get("mirrors", [])]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as e:
            print(f"  {url}: {e}")
            continue
        got = sha256(tmp)
        if got == src["sha256"]:
            tmp.replace(dest)
            print(f"  {dest.name}: {url}")
            return dest
        print(f"  {url}: sha256 mismatch ({got})")
    tmp.unlink(missing_ok=True)
    raise SystemExit(f"could not fetch {src['name']} with sha256 {src['sha256']}")


def fetch_git(src: dict, dest: Path) -> Path:
    """Shallow, sparse checkout of src["paths"] at the pinned commit."""
    git = ["git", "-C", str(dest), "-c", "core.hooksPath=/dev/null"]
    if (dest / ".git").exists():
        head = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head == src["commit"]:
            return dest
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(dest)], check=True)
    subprocess.run(git + ["remote", "add", "origin", src["url"]], check=True)
    subprocess.run(git + ["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", src["commit"]], check=True)
    dirs = [f"/{p}/" for p in src["paths"].values()]
    subprocess.run(git + ["sparse-checkout", "set", "--no-cone", *dirs], check=True)
    subprocess.run(git + ["checkout", "-q", src["commit"]], check=True)
    print(f"  {src['name']}: {src['url']}@{src['commit'][:12]}")
    return dest
