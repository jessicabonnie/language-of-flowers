# Data work: where it stands and how to pick it back up

This project has two data strands:

1. **The catalogue** of historical language-of-flowers works and their digitized copies.
2. **The meanings knowledge base:** what each source says each flower means, checked against the original books.

Both are usable now. The app can be built on the verified data, and the open items below add more data without changing anything built on top. *Status as of 2026-12-11.*

## On a new machine

```sh
scripts/setup-mac.sh        # uv, Python env, Ollama + models (see README)
scripts/rebuild-data.sh     # regenerates everything in data/ (about 15 minutes), then builds the KB
```

`rebuild-data.sh` is safe to re-run, because finished steps are skipped. It ends by checking whether `kb/data/` came out identical to the committed version. If it did, the pipeline reproduced itself.

**One file needs a human.** `data/sources/The_Ladies_Hand_Book_of_the_Language_of.pdf` is Hooper 1844. Download it by hand from https://books.google.com/books?id=qeZhAAAAcAAJ (Google shows a CAPTCHA, so don't try to script it) and save it under that name. Without it, the rebuild prints `MISSING` and Hooper's claims are left out of `verification.csv`. The ones already committed stay valid either way.

Optional local files, listed with their sources in `research/manual-ocr-sources.md`:
- the Zaccone 1866 Prado PDF;
- the Redouté *Liliacées* plates for the image-data work;
- catalogue OCR texts. Fetch those with `scripts/rebuild-data.sh --ocr` (which runs `tools/download_ocr.py`).

## What is committed and what is local

| | Committed (public repo) | Local only (`data/`, gitignored) |
|---|---|---|
| Catalogue | `research/catalogue.yaml` (source of truth), `catalogue.md` (rendered), link-check TSVs, sorting record | downloaded OCR texts and scans |
| Meanings | `kb/data/meanings_verified.csv` (4,291 claims checked against the originals), `kb/data/meanings_manual.csv` (verdicts checked by eye, keyed by claim hash), `kb/seed/*.yaml` | Elliott 2013 PDF and its extractions, source texts, `verification.csv`, review batches, `kb.sqlite` |

**Why the split:** Brent Elliott's 2013 paper (RHS Lindley Library Occasional Papers vol. 10) is in copyright. Its Table 2 serves only as an index of which source gives which meaning. Nothing quoting it may be committed: not the table, the cross-references or the review prompts. That is why the verdicts file uses claim hashes. The committed data cites only the public-domain 19th-century books.

## Meanings pipeline

```
Elliott PDF ──extract_elliott_table2.py──► data/derived/elliott_table2.csv (+ crossrefs)
Wikidata ─────fetch_wikidata_names.py────► data/derived/wikidata_names.csv
kb/seed/source_copies.yaml ─fetch_source_texts.py─► data/source-texts/<copy>/ (text, page map, column rows)
                     └──────────verify_meanings.py (+ kb/data/meanings_manual.csv)
                                 ├─► kb/data/meanings_verified.csv     (committed)
                                 └─► data/derived/verification.csv     (every claim, with status)
kb/build.py ─► data/kb.sqlite (local: + Elliott's plant ids and unverified claims)
           └─► --verified-only: from committed data alone
```

`kb/README.md` covers how matching works, the status by source and the data model.

## Open work, roughly in priority order

### Meanings
1. **580 claims still unverified.** 233 are from Ingram's essays; the rest are spread across sources. Check them with Claude Desktop:
   1. `uv run python tools/make_meaning_review.py` writes `data/derived/meaning-review/batch-NN.md` (21 batches of 40).
   2. Paste one batch into Claude Desktop. Save its TSV reply as `data/derived/meaning-review/results/batch-NN.tsv`.
   3. `uv run python tools/make_meaning_review.py --apply` loads the replies into `kb/data/meanings_manual.csv`.
   4. Run `tools/verify_meanings.py`, then `kb/build.py`, then commit `kb/data/`.
   - Results are keyed by claim, so batches can be done in any order, a few at a time.
   - Apply all saved results before regenerating batches: regenerating drops the done claims and renumbers the rest.
2. **Independent plant identifications.** The committed data has none, because Elliott's are his own work. Look names up in Wikidata or POWO; `tools/fetch_wikidata_names.py` already maps taxon to common names.
3. **More sources than Elliott's 13.** The catalogue now holds further dictionaries, for example the 1820 German La Tour (`latour-blumensprache-symbolik-des-pflanzenreichs`), Zaccone 1855–1887, Jazmín 1870 and the German Blumensprachen. Adding them needs a dictionary extractor that doesn't depend on Elliott's index: parse "plant … meaning" rows from the OCR, or from rebuilt rows for two-column pages.
4. Polarity and concept tags, more combination rules (La Tour; the "Flower Language in Bouquets" section of the c.1877 Ward Lock book), synonyms into `emblem_name`, and a review of emblem parsing. See "Not done yet" in `kb/README.md`.

### Catalogue
1. **Six finds left out** of `research/link-check-sorting.md`: a postcard whose ID was cut off, and 2 BHL items that need a browser. The other 3 are out of scope.
2. **Godey's 1868 November and December issues:** the end of the floral dictionary, T to Z, may be there under a garbled heading. Read the "Arm-Chair" pages by eye.
3. Broken or blocked links (status in `research/manual-link-check-results.tsv`), and `has_dictionary: unknown` on many new works.
4. **To add a find:** edit `research/catalogue.yaml` in its own style (every string double-quoted). Then run `uv run python tools/render_catalogue.py --check` and `tools/render_catalogue.py`.

## Tools

| Tool | What it does |
|---|---|
| `tools/check_links.py` | Checks every URL in `research/*.md` (official APIs for IA and HathiTrust; BHL marked NEEDS_BROWSER) and writes `research/link-check.tsv` |
| `tools/make_browser_prompt.py` | Writes the Claude Desktop link-check prompt from `link-check.tsv` |
| `tools/europeana_paste_to_tsv.py`, `europeana_dedupe.py` | Turn pasted Europeana search pages into result rows and dedupe them (from the browser-check session) |
| `tools/merge_link_check.py` | Folds browser link-check results into `catalogue.yaml`; lists unmatched finds |
| `tools/sort_link_check_finds.py` | The recorded decisions for those unmatched finds (idempotent) |
| `tools/render_catalogue.py` | `catalogue.yaml` → `catalogue.md`; `--check` validates |
| `tools/download_ocr.py` | OCR texts of catalogue items → `data/ocr/` |
| `tools/extract_elliott_table2.py` | Elliott Table 2 → CSV (local) |
| `tools/fetch_wikidata_names.py` | Common names by taxon (local) |
| `tools/fetch_source_texts.py` | Texts of the sources in `kb/seed/source_copies.yaml`, including column rows and hand-downloaded PDFs |
| `tools/verify_meanings.py` | Matches claims against the originals and applies verdicts checked by eye |
| `tools/make_meaning_review.py` | Claude Desktop review batches, and `--apply` for the replies |
| `kb/build.py`, `kb/interpret.py` | Build the SQLite KB; read bouquets (combinations, grammar) |

## Things to know
- **Intel Mac:** uv lives in `~/.local/bin`. Scripts add it to `PATH`.
- **Untrusted files:** run scripts that read downloaded files with `uv run python -I`.
- **Blocked sites:** don't work around bot protection. Cloudflare-blocked sites (BHL, some national libraries) go to a browser session instead.
- **Data-only commits:** commit `kb/data/` and `research/` changes on their own, so the app can pick up a new data version cleanly.
