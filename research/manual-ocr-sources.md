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

**Redouté, *Les Liliacées* (Paris, 1802–1816), Missouri Botanical Garden scans on
the Internet Archive.** These are public-domain plates for the image-data work,
standing in for the c82.net page, which is blocked. To fetch
the rest again, run:

```sh
cd data/sources
for v in 1802_redoute-liliacees-vol1:mobot31753000795747 redoute-liliacees-vol2:mobot31753002806674 1807_redoute-liliacees-vol3:mobot31753002806682 1808_redoute-liliacees-vol4:mobot31753002806690 1809_redoute-liliacees-vol5:mobot31753002806708 1812_redoute-liliacees-vol6:mobot31753002806716 redoute-liliacees-vol7:mobot31753002806724 1816_redoute-liliacees-vol8:mobot31753002806732 ; do
  curl -L -o "${v%%:*}_ia-${v##*:}.pdf" "https://archive.org/download/${v##*:}/${v##*:}.pdf"
done
```

| File | Volume | Item page |
|---|---|---|
| `1802_redoute-liliacees-vol1_ia-mobot31753000795747.pdf` | 1 (1802) | https://archive.org/details/mobot31753000795747 |
| `redoute-liliacees-vol2_ia-mobot31753002806674.pdf` | 2 (year not on the scanned title page) | https://archive.org/details/mobot31753002806674 |
| `1807_redoute-liliacees-vol3_ia-mobot31753002806682.pdf` | 3 (1807) | https://archive.org/details/mobot31753002806682 |
| `1808_redoute-liliacees-vol4_ia-mobot31753002806690.pdf` | 4 (1808) | https://archive.org/details/mobot31753002806690 |
| `1809_redoute-liliacees-vol5_ia-mobot31753002806708.pdf` | 5 (1809) | https://archive.org/details/mobot31753002806708 |
| `1812_redoute-liliacees-vol6_ia-mobot31753002806716.pdf` | 6 (1812) | https://archive.org/details/mobot31753002806716 |
| `redoute-liliacees-vol7_ia-mobot31753002806724.pdf` | 7 (year not on the scanned title page) | https://archive.org/details/mobot31753002806724 |
| `1816_redoute-liliacees-vol8_ia-mobot31753002806732.pdf` | 8 (1816) | https://archive.org/details/mobot31753002806732 |
| `1808_redoute-liliacees-vol4_ia-mobot31753002806690_chocr.html.gz` | 4, IA hOCR text layer | https://archive.org/download/mobot31753002806690/mobot31753002806690_chocr.html.gz |

**Other PDFs**

| File | What it is | Where to get it |
|---|---|---|
| `1866_zaccone-nouveau-langage-fleurs_prado-mad501.pdf` | Source PDF for the Prado OCR text above (`Mad_501__1073030.pdf`) | https://bibliotecadigital.museodelprado.es/pradobib/es/bib/10453.do (Cloudflare; download by hand) |
| `1854_torre-pasatiempo-damas-cuba_bne-0000097859.pdf` | José María de la Torre, *Pasatiempo de las damas de la Isla de Cuba* (Havana 1854, 80 p., BNE HA/15604), downloaded by Captain 2026-12-11 | http://bdh-rd.bne.es/viewer.vm?id=0000097859&page=1 or https://bnedigital.bne.es (search "Pasatiempo de las damas"); BNE security check, download by hand |
