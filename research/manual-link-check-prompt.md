# Prompt for Claude Desktop: links that block automated access

Paste everything below the line into Claude Desktop with Claude in Chrome (or the
built-in browser) enabled. These are the links that `tools/check_links.py` could not
verify because the site blocks scripts (currently the Biodiversity Heritage Library,
which sits behind a Cloudflare challenge, and Cornell's digital collections). This list is regenerated as the remaining
research files come in.

---

I'm cataloguing 19th-century "language of flowers" (floriography) books that are freely available online. A script verified most links, but the sites below block automated requests, so I need you to check them in the browser like a normal reader would. Please use your browser tools (Claude in Chrome or the built-in browser). Open each page and read it. Don't try to work around any block or CAPTCHA: if a page shows one, mark it `BLOCKED` and move on.

## Part 1: verify each link

For each URL below:
1. Open it and confirm it loads the work described next to it.
2. Record the title, author, year, publisher and holding library exactly as the page shows them.
3. Note whether the full scan is viewable, and whether the page offers PDF and/or OCR-text downloads. If it does, record the direct download URLs.
4. For `bibliography/` pages, which can list several volumes, list every item they contain with its own `item/` URL and year.

| # | URL | What our catalogue says it is |
|---|-----|-------------------------------|
| 1 | https://www.biodiversitylibrary.org/item/281647 | *Flora's Pocket Dictionary: A Lexicon of the Language and Sentiment of Flowers*, Philadelphia: Porter & Coates, 1870 |
| 2 | https://www.biodiversitylibrary.org/item/290157 | *The Language of Flowers: A Complete Alphabet of Floral Emblems*, New York: Dick & Fitzgerald, 1875 |
| 3 | https://www.biodiversitylibrary.org/bibliography/18389 | Possibly Elizabeth Wirt, *Flora's Dictionary*, an illustrated edition "embellished by Miss Ann Smith" (Baltimore, 1837–1855). Unconfirmed: record what it actually is, and whether Ann Smith is credited |
| 4 | https://www.biodiversitylibrary.org/bibliography/58619 | Same as #3: possibly an illustrated Wirt *Flora's Dictionary*. Record what it actually is, and whether Ann Smith is credited |
| 5 | https://www.biodiversitylibrary.org/item/269444 | Henry Phillips, *Floral Emblems: or a Guide to the Language of Flowers*, "New edition", London: Saunders & Otley, 1831 |
| 6 | https://www.biodiversitylibrary.org/item/290153 | *The Language of Flowers; with Illustrative Poetry* (Shoberl), London: Saunders & Otley, 1841, with 8 colour plates by B. George (possibly this edition) |
| 7 | https://www.biodiversitylibrary.org/item/281561 | Robert Tyas, *The Sentiment of Flowers; or, Language of Flora*, "Second Edition", London: R. Tyas, 1841 |
| 8 | https://www.biodiversitylibrary.org/bibliography/160099 | *The Floral Telegraph; or, Affection's Signals*, London: Saunders & Otley, [c. 1850] reissue |
| 9 | https://www.biodiversitylibrary.org/item/265193 | *The Language of Flowers*, Warne's Bijou Books, London: Warne, 1868, adapted from Laura Valentine's *Language and Sentiment of Flowers* |
| 10 | https://www.biodiversitylibrary.org/item/290158 | *The Language of Flowers: an Explanation of the Ideas and Sentiments conveyed by the various Members of the Floral World*, London, [1878] |
| 11 | https://digital.library.cornell.edu/catalog/flow2655837 | Cornell University Library Digital Collections, Isabel Zucker language-of-flowers collection (sample record). Record the item, then browse the collection and list any titles in it |
| 12 | https://extension.wvu.edu/files/d/09ceadb3-6814-4c2d-9e66-2a8816a84956/wlg-700-foral-design-bloom-room-digital.pdf | WVU Extension floral design guide (modern, not a catalogue item). Just confirm it opens and note what it says about bouquet proportions (the 1.5–2× rule) |

## Part 2: sweep BHL for anything we're missing

Open https://www.biodiversitylibrary.org/subject/Flower+language and go through every page of results. Then also search BHL for "language of flowers", "langage des fleurs", "Blumensprache", "floral emblems" and "flower lore". For every result published before 1930, record the title, author, year, publisher, language, holding library, item URL, and whether it seems to contain a flower-to-meaning dictionary (check the table of contents or skim the pages if it isn't obvious).

## Part 3: download the OCR text (small files only)

For every item you verified as a language-of-flowers book in Parts 1 and 2, download the plain OCR text (`.txt`) from BHL's download menu, not the PDF. Save each file as `<year>_<short-title>_bhl<itemID>.txt`. Ask me where to save them before the first download.

## What to give back

Reply with one tab-separated table I can paste into a file, with this header:

```
status	url	title	author	year	publisher	language	holding_library	full_view	pdf_url	ocr_txt_url	has_dictionary	notes
```

- `status` must be `OK` (matches the description), `MISMATCH` (loads but is a different work; say what it is in `notes`), `BROKEN`, `BLOCKED`, or `NEW` (found in Part 2).
- `has_dictionary` must be `yes`, `no` or `unsure`.

After the table, list the files you downloaded.
