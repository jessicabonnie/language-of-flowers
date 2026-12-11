# OCR texts that must be fetched by hand

`data/` is gitignored. Most of `data/ocr/` is rebuilt by
`uv run python tools/download_ocr.py`, which reads
`research/manual-link-check-results.tsv`. The files below come from sites that
block scripts (Cloudflare), so the script can't fetch them. To rebuild them on
a new computer, open each page in a normal browser, download the text or PDF
it offers, and save it under the file name given.

| File in `data/ocr/` | Work | Where to get it |
|---|---|---|
| `1866_nouveau-langage-fleurs-avec_prado10453.txt` | Zaccone (intro.), *Nouveau langage des fleurs avec leur valeur symbolique…*, Paris, Hachette, 1866. Prado copy Mad/501 | https://bibliotecadigital.museodelprado.es/pradobib/es/bib/10453.do : download the PDF (`Mad_501__1073030.pdf`) and save its text, e.g. `pdftotext Mad_501__1073030.pdf` |
