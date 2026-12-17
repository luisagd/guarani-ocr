#!/usr/bin/env bash
# Fine-tune tessdata_best script/Vietnamese on rendered line images with tesstrain,
# then copy it to models/grn.traineddata and print its sha256.
# usage: bash train/train.sh GT_DIR [MAX_ITERATIONS]
set -euo pipefail
root=$(realpath "$(dirname "$0")/..")
gt=$(realpath "$1"); iters=${2:-20000}
td=$root/data/tessdata; out=$root/data/train
export PY=${PY:-python3}

bash "$root/train/lstmf.sh" "$gt" "$root/tesstrain" "$td" "${JOBS:-4}"

# NORM_MODE 2: combining marks stay separate unichars, so g + U+0303 (g̃) can be learned.
TESSDATA_PREFIX=$td make -C "$root/tesstrain" training \
  MODEL_NAME=grn START_MODEL=Vietnamese TESSDATA="$td" NORM_MODE=2 MAX_ITERATIONS="$iters" \
  DATA_DIR="$out" GROUND_TRUTH_DIR="$gt" PY_CMD="$PY"

mkdir -p "$root/models"
cp "$out/grn.traineddata" "$root/models/grn.traineddata"
(cd "$root/models" && sha256sum grn.traineddata)
