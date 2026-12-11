# Meanings knowledge base

SQLite database of what historical sources say flowers mean, built from data files.

```sh
uv run python kb/build.py            # -> data/kb.sqlite
uv run pytest                        # interpreter tests (no copyrighted data needed)
```

## Where the data comes from
- **`kb/data/meanings_verified.csv`** (committed) holds meaning claims checked against the original 19th-century books, which are public domain.
  - Each row gives the source, the meaning as printed, the digitized copy, the scan page and a link to it.
  - These are the knowledge base's primary data.
- **`kb/seed/*.yaml`** (committed):
  - **`sources.yaml`:** the sources.
  - **`source_copies.yaml`:** which digitized copy of each source is checked.
  - **`combinations.yaml`:** multi-flower emblems.
  - **`grammar_rules.yaml`:** presentation rules, quoted from the 19th-century books.
- **Brent Elliott (2013), Table 2** (local only, in copyright). It was the index for verification: it says which source gives which meaning for about 830 plants.
  - Its Latin identifications, and the claims not yet verified, load into a local build with `verified_original = 0`.
  - `uv run python kb/build.py --verified-only` builds from committed data alone.

### Verifying against the originals
```sh
uv run python tools/fetch_source_texts.py        # OCR / transcriptions -> data/source-texts/
uv run python tools/extract_elliott_table2.py data/sources/elliott-2013-victorian-language-of-flowers.pdf data/derived/elliott_table2.csv
uv run python tools/verify_meanings.py           # -> kb/data/meanings_verified.csv (+ data/derived/verification.csv)
uv run python kb/build.py
```
How `verify_meanings.py` works:
1. **Split each cell into claims.** For example, "Sourness of temper; as Barberry tree, Sharpness" becomes two claims, each under its printed name.
2. **First pass, name then meaning.** It looks for the plant name (or a synonym from Elliott's cross-references and shared identifications), then the meaning printed right beside it.
3. **Second pass, meaning then name.** It finds the meaning, then checks the name printed next to it against our names or Elliott's Latin genus. This catches French names (acanthe/acanthus) and renamed entries.
4. **Matching tolerance.** The matching allows for OCR errors, missing accents and the long s (ſ).
5. **Thresholds.** A score of 90 or more counts as `verified`, and 75–89 as `probable` (not committed).

A hand check of a random sample of 40 verified claims found no clear errors, after requiring that short meanings sit within 40 characters of the name.

Status (2026-12-11): 4,291 of 4,871 claims are verified (88%). Pages set in two columns (La Tour, Delachénaye, Bourne) are rebuilt as rows from the OCR word coordinates. French and older English plant names come from Wikidata common names, looked up by Elliott's Latin identifications (`tools/fetch_wikidata_names.py`, local).

| Source | Verified / claims | Notes |
|---|---|---|
| Phillips 1825 | 302 / 306 | |
| Miller 1847 | 97 / 103 | 1855 printing |
| Tyas 1853 | 303 / 334 | 1869 and 1841 printings |
| Tyas 1869 | 78 / 82 | |
| Greenaway 1884 | 696 / 739 | Gutenberg text |
| Ward Lock c.1877 | 517 / 556 | |
| New York *Language and Poetry of Flowers* | 667 / 765 | 1878 and 1884 Hurst issues |
| Ingram 1869 | 527 / 760 | essay format; many meanings sit in prose |
| Catholic 1861 | 250 / 259 | third-party transcription (Wayback Machine); no scan found |
| Delachénaye 1811 | 152 / 184 | |
| La Tour [1819] | 201 / 250 | |
| Bourne 1833 | 40 / 72 | index table OCR is poor |
| Hooper 1844 | 461 / 461 | Google Books PDF, downloaded by hand into `data/sources/` (CAPTCHA); its text layer has no word spaces, so it is matched on letters only |

Verdicts checked by eye are kept in `kb/data/meanings_manual.csv`, keyed by a hash of the claim, so Elliott's wording is not committed. Verdicts are yes, variant (with the printed wording), no, or unclear. `tools/verify_meanings.py` applies them. The 23 Hooper claims the matcher missed were checked against the page images this way. For the remaining 580, `tools/make_meaning_review.py` writes Claude Desktop prompts in batches of 40 to `data/derived/meaning-review/` (local, since they quote Elliott). `--apply` reads the replies back from `results/*.tsv`. Re-run `verify_meanings.py` and `kb/build.py` afterwards.

Random samples were checked by hand: 40 English, 30 French and 30 Hooper verified claims. None showed a clear error, and only one French claim looked doubtful.

## Model
- **`source`:** a historical work. **Profiles** are sets of sources (e.g. Victorian English, French, Catholic). Meanings are only read within a profile, because sources disagree.
- **`plant`:** a taxon, from Elliott's identifications. A `confidence` value marks `?` and "or" identifications as uncertain.
- **`emblem`:** what a source assigns a meaning to: a plant, optionally narrowed by colour, part or state (yellow rose, rosebud, dried white rose).
- **`meaning`:** one claim by one source, never merged with others. Its `polarity` and its `concept` tags are left for human review, because LLM-labelled polarity would reintroduce invented meanings.

## Non-independence
Flower meanings in a bouquet are not independent, so `kb/interpret.py` reads a whole bouquet:

1. **Combinations** (`emblem.kind = 'combination'`). A set of flowers with its own meaning *replaces* its members' meanings. For example, marigold (grief) + cypress (mourning) = **Despair**, and red + white roses = **Unity**.
2. **Arrangements** (`kind = 'arrangement'`). These are combinations that also depend on placement, using the roles `centre`, `surround`, `over`, `under` and `ground`. For example, rosebuds *under* a full-blown rose = **Secrecy**, and a violet *surrounded by* leaves = **hidden love**. If the stems are present but not placed that way, the reader warns what the arrangement *would* say.
3. **Presentation grammar** (`grammar_rule`). These rules come from the sources' own rule lists and are data (JSON conditions), not code:
   - **Stem rules:** leaves on (affirm) or stripped (negate); reversed (contradict); inclined left or right (I / thou); thorns removed from a rosebud ("I fear no longer; I hope").
   - **Bouquet rules:** where the ribbon knot sits; "particle" leaves such as a laurel leaf twisted round the bouquet = "I am".
   - Rules conflict between books (Milner 1852 and the New York 1880s book give opposite sides for "I"), so only the profile's rules apply, and conflicts are reported.

Two uses:
- **Selection check:** the selection step should read back any candidate bouquet and compare the reading with the intended message. That catches accidental combinations and negations.
- **Image check:** `Reading.render_requirements()` lists what the image must show, because the grammar is visual. Leaves must stay on stems, or the meaning is negated. Heads must be upright, because reversed means "contradicted". Arranged members go in their positions. Particles and the ribbon knot must be visible.

## Not done yet
- **Remaining claims:**
  - **Probable and not-found claims:** check the rest by hand. `data/derived/verification.csv` has a scan link for each.
- **Plant identifications:** the committed data has none yet, because Elliott's are his work. Identify plants independently, e.g. via Wikidata or POWO by name.
- **Synonyms:** Elliott's cross-references ("Achillea, see Milfoil") are extracted locally, for matching only.
- Emblem parsing (colour, part, state) is heuristic (`parse = 'auto'`) and needs review.
- Several combination members have no meanings of their own yet: `violet-leaves`, plus the particle leaves created by grammar rules.
- Further combination rules need finding in the primary sources; La Tour and the "Flower Language in Bouquets" section of the c.1877 Ward Lock book are likely places.
- Polarity and concept tags still need human review.
