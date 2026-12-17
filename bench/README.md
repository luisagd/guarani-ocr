# bench

Line-level OCR benchmark for Guaraní.

| set | lines | chars | source |
|---|---|---|---|
| `ogp/` | 122 | 9,827 | real scans: 8 pages of the Paraguay Open Government Action Plan 2016–2018, Guaraní edition |
| `synth/` | 577 | 28,844 | `corpus/out/eval.txt` rendered in held-out fonts (Caladea, Caladea Bold, DejaVu Serif) |

## ogp

- Source: [Paraguay_NAP_2016-2018_Guarani.pdf](https://www.opengovpartnership.org/wp-content/uploads/2017/04/Paraguay_NAP_2016-2018_Guarani.pdf) (sha256 `994d06b0…be5b`), pages 3, 4, 5, 6, 8, 9, 12 (Calibri prose) and 18 (Arial table cells).
- Pages are rendered at 300 dpi gray, and each line is cut from Tesseract's line boxes. `manifest.tsv` has the page, the pixel box, the PNG sha256 and a note per line.
- The PDF itself is not in the repo. `python bench/ogp/build.py verify` downloads it and checks that every crop rebuilds pixel for pixel.
- **Ground truth was transcribed by an AI model (Claude), not by native speakers.** Each line was read from the zoomed image and then checked two ways: against the PDF text layer, where its Identity-H fonts give correct Unicode (that layer drops most of the other characters), and against the output of the private reference model listed in `RESULTS.md`. Status `ai_checked` means every word agrees with the image; it does not mean the line was reviewed by a person. Corrections are welcome.
- Text is kept exactly as printed, typos included (`kekopete`, `va’ẽkue`, `guive ,`). Apostrophes are kept as printed: mostly `’`, with a few `'`. g̃ is written as `g` + U+0303.
- Licence: the text is an official administrative document of the Paraguayan State. Paraguay's copyright law (Ley 1328/98, art. 8.2) excludes official texts from protection.

## synth

```
python bench/synth/render.py            # corpus/out/eval.txt -> bench/synth/lines/ (not committed)
```

The fonts are pinned in `synth/fonts.txt` and are never used in training. The script needs `text2image` (tesseract training tools) and Pillow.

## eval

```
python bench/eval.py --set bench/ogp/lines --set bench/synth/lines \
    models/grn.traineddata path/to/spa.traineddata path/to/Latin.traineddata:map --json out.json --md out.md
```

- Scores are CER and WER (Levenshtein). CER counts graphemes, so g̃ is one unit.
- Each score has two versions: strict, and "folded", where `’ ‘ ʼ ꞌ ´` count as `'`.
- It also reports CER on lines that contain ẽ ĩ ũ ỹ g̃, and how often each of ã ẽ ĩ õ ũ ỹ g̃ ñ ý was read correctly.
- `:map` folds the look-alike glyphs that stock models output for Guaraní nasals (ï→ĩ, ğ→g̃, …).

## Results

See [RESULTS.md](RESULTS.md). The private reference model listed there is a Vietnamese fine-tune trained on text that cannot be redistributed; it is not released.
