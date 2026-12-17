#!/usr/bin/env bash
# Write the missing .box and .lstmf files for every line image in a ground-truth dir.
# Faster than tesstrain's `make lists` for many thousands of files.
# usage: bash train/lstmf.sh GT_DIR TESSTRAIN_DIR TESSDATA_DIR [JOBS]
set -euo pipefail
here=$(dirname "$(realpath "$0")")
gt=$1; tt=$(realpath "$2"); td=$(realpath "$3"); jobs=${4:-4}
py=${PY:-python3}
# lstm.train is tesseract's own config (copied here so no system tessdata is needed)
export OMP_THREAD_LIMIT=1 PYTHONIOENCODING=utf-8 TESSDATA_PREFIX=$td CFG=$here/lstm.train
cd "$gt"
missing() { for f in *.tif; do b=${f%.tif}; [ -s "$b.$1" ] || echo "$b"; done; }
missing box | xargs -r -P "$jobs" -I{} sh -c "$py $tt/generate_line_box.py -i {}.tif -t {}.gt.txt > {}.box"
missing lstmf | xargs -r -P "$jobs" -I{} sh -c \
  'tesseract {}.tif {} -l Vietnamese --psm 13 "$CFG" >/dev/null 2>&1 || echo "FAIL {}"'
echo "lstmf: $(ls | grep -c '\.lstmf$') / $(ls | grep -c '\.tif$')"
