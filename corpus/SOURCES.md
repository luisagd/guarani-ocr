# Corpus sources

`build.py` downloads these pinned files (see `sources.toml`) and writes the training and eval text to `out/`. Downloads and output are not committed.

| source | pin | licence | used for |
|---|---|---|---|
| Guaraní Wikipedia, pages-articles dump | `gnwiki-20261201`, sha256 `58d8e38b…` | CC BY-SA 4.0 | gn lines |
| Mozilla Firefox localization (`gn`, `es-AR`) | mozilla-l10n/firefox-l10n@`635f359d` | MPL-2.0 | gn and es lines |
| Ley N° 4251/2010 de Lenguas, guaraniayvu.org (`/LanguageLaws`, `/LanguageLaws/Guarani`) | sha256 `a2740e71…`, `07e69a40…` | not protected (PY Ley 1328/98 art. 8.2) | gn and es lines |
| Jojajovai (pln-fing-udelar/jojajovai@`d5511aee`) | sha256 `9edc823f…` | MIT | **filter only**: lines overlapping its dev/test splits are dropped; none of its text is used |

## NOTICE lines

```
Training text for the Guaraní model was built from:
- Guaraní Wikipedia (gn.wikipedia.org), dump of 2026-12-01, by its contributors. CC BY-SA 4.0.
  https://dumps.wikimedia.org/gnwiki/20261201/
- Mozilla Firefox localizations (gn, es-AR), mozilla-l10n/firefox-l10n at 635f359d1a235b7dc14e5d898e3d994b947b0d92. MPL-2.0.
  https://github.com/mozilla-l10n/firefox-l10n
- Ley N° 4251/2010 de Lenguas (Paraguay), Spanish and Guaraní texts as published on guaraniayvu.org.
  Official legislative text and translation, not subject to copyright under Ley 1328/98 art. 8.2. Source: https://guaraniayvu.org/LanguageLaws
```

## Caveats

- **Wikipedia dumps expire.** Dated dumps stay on dumps.wikimedia.org for a few months. A mirror is pinned as a fallback; after both are gone, move the pin to a newer dump and its sha256 (the output then changes).
- **CC BY-SA and MPL on a trained model.** The text itself is not redistributed. Whether a model trained on it is an adaptation is unsettled, so the NOTICE credits both sources anyway.
- **Ley 4251.** The exemption covers the law text, not the website. guaraniayvu.org states no licence. Only the text is used, and the source is cited as art. 8.2 requires. This is a reading of the law, not legal advice. The Spanish page has no matching archive.org snapshot (the Guaraní one does).
- **Overlap with eval sets.** Jojajovai dev/test (which hold the AmericasNLP gn–es sets) are used to drop lines that share a 5-word shingle with them. This drops about 220 Ley lines, 189 Firefox lines and 2,700 Wikipedia lines. FLORES, Tatoeba, BOUQuET and Belebele are not checked; no overlap is expected from these sources, but it has not been verified.
- **ꞌ (U+A78C).** Guaraní Wikipedia often writes the puso as ꞌ. Fonts without that glyph must be skipped for those lines when rendering.
- **g̃ respelling.** About 4% of Guaraní lines are copies in which a word that the sources also spell with g̃ (hag̃ua, g̃uarã, og̃uahẽ, ag̃a…) is respelled that way. This brings g̃ lines to 10%. Only words seen at least 5 times with g̃ are used.
