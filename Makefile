# Guaraní OCR. Typical run: make corpus render train eval
PY    ?= .venv/bin/python
JOBS  ?= 4
ITERS ?= 20000
LINES ?=
MODEL ?= models/grn.traineddata
SETS  ?= bench/ogp/lines bench/synth/lines
REPO  ?= luisagd/guarani-ocr
RELEASE ?= v0.1.0
GT    := data/ground-truth
TESSTRAIN_REV := 405346a3a67d8e4e049341d1da6a4b752e0b8351

.PHONY: corpus fonts dict model render train eval ocr clean

corpus:
	$(PY) -I corpus/build.py

fonts:
	$(PY) -I train/fetch.py fonts
	$(PY) -I train/patch_fonts.py data/fonts data/fonts-render

dict:
	$(PY) -I train/fetch.py dict

model:
	curl -fL -o $(MODEL).part https://github.com/$(REPO)/releases/download/$(RELEASE)/grn.traineddata
	mv $(MODEL).part $(MODEL)
	cd models && sha256sum -c SHA256SUMS

data/tessdata/Vietnamese.traineddata:
	$(PY) -I train/fetch.py start-model

tesstrain:
	git init -q $@
	git -C $@ fetch -q --depth 1 https://github.com/tesseract-ocr/tesstrain $(TESSTRAIN_REV)
	git -C $@ checkout -q FETCH_HEAD

render: fonts
	JOBS=$(JOBS) $(PY) -I train/render.py corpus/out/train.txt $(GT) $(LINES)

train: tesstrain data/tessdata/Vietnamese.traineddata
	PY=$(abspath $(PY)) JOBS=$(JOBS) bash train/train.sh $(GT) $(ITERS)

bench/synth/lines:
	$(PY) -I bench/synth/render.py -j $(JOBS)

eval: $(filter bench/synth/lines,$(SETS))
	$(PY) -I bench/eval.py $(addprefix --set ,$(SETS)) -j $(JOBS) $(MODEL)

# make ocr IN=scan.pdf [OUT=out] [ARGS="--format hocr"]
ocr:
	$(PY) -m grnocr --model $(MODEL) -o $(or $(OUT),out) $(ARGS) $(IN)

clean:
	rm -rf $(GT) data/train out
