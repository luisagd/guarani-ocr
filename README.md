# guarani-ocr

A Tesseract model for Paraguayan Guaraní (ã ẽ ĩ õ ũ ỹ g̃, ñ, puso), trained only on openly licensed text.

## What's inside

- `grnocr/`: a small CLI that OCRs PDFs and images, with optional glyph and diacritic fixes
- `corpus/`: downloads and builds the training and eval text from open sources
- `train/`: renders line images and fine-tunes `script/Vietnamese` with tesstrain
- `bench/`: a line-level benchmark (122 real lines, 577 synthetic) and the eval script
- the model `grn.traineddata` is a [release asset](https://github.com/luisagd/guarani-ocr/releases/tag/v0.1.0)

## Install

Needs Python 3.11+, `tesseract` 5 and `poppler-utils`. Training also needs the Tesseract
training tools (`text2image`, `lstmtraining`, `combine_tessdata`), `git` and `curl`.

```
uv venv .venv && uv pip install -e '.[train]'
make model                      # download models/grn.traineddata (v0.1.0) and check its sha256
```

## Usage

```
grnocr page.png                 # text to stdout
grnocr scan.pdf -f hocr -o out  # one file per page; also txt, tsv
make dict && grnocr --postcorrect scan.pdf
make ocr IN=scan.pdf            # same, through make
make eval SETS=bench/ogp/lines  # benchmark
make corpus render train        # retrain from scratch (CPU, several hours)
```

## Results

CER and WER in %, one line per image, apostrophes folded. Details in [bench/RESULTS.md](bench/RESULTS.md).

| model | ogp CER | ogp WER | ogp g̃ | synth CER | synth WER | synth g̃ |
|---|---|---|---|---|---|---|
| **grn** | **0.74** | **4.57** | **45/53** | **0.26** | **1.57** | **40/42** |
| spa | 4.56 | 30.48 | 0/53 | 2.61 | 17.25 | 0/42 |
| script/Latin | 2.74 | 16.78 | 0/53 | 1.87 | 11.56 | 0/42 |
| script/Latin+map | 1.18 | 8.06 | 44/53 | 1.07 | 6.84 | 39/42 |
| script/Vietnamese | 4.18 | 23.67 | 0/53 | 1.40 | 8.70 | 0/42 |

## Limitations

- g̃ is still misread on some real pages (`hagjua`, `hag̃ĩua`).
- The model is trained on synthetic renders only; old or degraded scans will do worse.
- The `ogp` ground truth was transcribed by an AI model (Claude), not by native speakers, and ogp also guided model selection.
- `synth` uses held-out text and fonts, but it is easier than real text.

## License

Code and model: Apache-2.0. Third-party credits, including the training text
(Guaraní Wikipedia, CC BY-SA 4.0; Firefox localizations, MPL-2.0), are in [NOTICE](NOTICE).
The `bench/ogp` images and ground truth are an official Paraguayan text, not protected
under Ley 1328/98 art. 8.2. An earlier model trained on private text is not released.
