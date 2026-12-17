# Results

`make eval`, Tesseract 5.5.5, one line per image (`--psm 7`). CER and WER are in %, with
apostrophes folded (’ ꞌ → '). `+map` folds stock look-alikes (ï → ĩ, ğ → g̃, …) as
`grnocr --fix-glyphs` does. The g̃ column counts correctly read g̃.

| model | ogp CER | ogp WER | ogp g̃ | synth CER | synth WER | synth g̃ |
|---|---|---|---|---|---|---|
| **grn** (this repo) | **0.74** | **4.57** | **45/53** | **0.26** | **1.57** | **40/42** |
| spa | 4.56 | 30.48 | 0/53 | 2.61 | 17.25 | 0/42 |
| script/Latin | 2.74 | 16.78 | 0/53 | 1.87 | 11.56 | 0/42 |
| script/Latin+map | 1.18 | 8.06 | 44/53 | 1.07 | 6.84 | 39/42 |
| script/Vietnamese | 4.18 | 23.67 | 0/53 | 1.40 | 8.70 | 0/42 |
| script/Vietnamese+map | 3.53 | 20.27 | 0/53 | 1.05 | 6.41 | 0/42 |
| earlier model, non-public training text (not released) | 1.07 | 5.98 | 20/53 | 0.42\* | 2.78\* | 22/42\* |

On both sets grn reads ã ẽ õ ũ ỹ ñ ý without error and ĩ 177/178. Stock models are tessdata_best@e12c65a9.

\* Its private training text partly overlaps the synth text, so its synth scores are not comparable.

- `ogp`: 122 real lines (9,827 chars) from the Paraguayan Open Government plan, Calibri and Arial.
  Ground truth was transcribed by an AI model (Claude) and checked against the PDF text layer;
  it has not been reviewed by a native speaker. ogp was also used to diagnose the Carlito patch
  and to pick the run, so it is not a fully untouched test set.
- `synth`: 577 held-out corpus lines rendered in fonts never used for training (Caladea, DejaVu Serif).
  Its g̃ lines include respelled variants (see `corpus/SOURCES.md`), and 60 lines are
  template-generated as in training, so it is easier than real text.
- `grn`: fine-tuned from tessdata_best `script/Vietnamese` on synthetic lines only: 10,000
  iterations, then resumed from the checkpoint to 20,000. A clean `make train` gives a close
  but not identical model. sha256 in `models/SHA256SUMS`. Rendered and trained with
  Tesseract 5.5.5 (text2image, lstmtraining) and Pango 1.59.0.

## Known limitations

- g̃ is still misread on some real pages (45/53 on ogp). Typical errors are `hagjua` and, in
  full-page mode (`--psm 3`), `hag̃ĩua`; `--postcorrect` cannot fix the latter because ĩ is a
  normal letter.
- Other remaining ogp errors include `oñemoñe’Áẽ` and `mba’øe`.
- In Carlito the patched ꞌ looks the same as `'`, so the model may print either. Scores fold
  apostrophes for this reason.
