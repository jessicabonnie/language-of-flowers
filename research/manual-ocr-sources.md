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

## Other files kept in `data/sources/`

These aren't OCR texts, but they live in the gitignored `data/` folder too.
Fetch them again from the links below.

| File in `data/sources/` | What it is | Download |
|---|---|---|
| `1802_redoute-liliacees-vol1_ia-mobot31753000795747_bw.pdf` | Redouté, *Les Liliacées*, vol. 1 (1802), Missouri Botanical Garden scan; public-domain plates for the image-data work | https://archive.org/download/mobot31753000795747/mobot31753000795747_bw.pdf |
