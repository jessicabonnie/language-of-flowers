# Meanings knowledge base

SQLite database of what historical sources say flowers mean, built from data files.

```sh
uv run python kb/build.py            # -> data/kb.sqlite
uv run pytest                        # interpreter tests (no copyrighted data needed)
```

## Where the data comes from
- **`kb/seed/*.yaml`** (committed):
  - **`sources.yaml`:** the historical works.
  - **`combinations.yaml`:** multi-flower emblems.
  - **`grammar_rules.yaml`:** presentation rules, quoted from the 19th-century books.
- **Brent Elliott (2013), Table 2** (*not committed*). It compares 13 sources' meanings for about 830 plant headwords, 1811–1880s.
  - The paper is in copyright, so the PDF and its extraction stay in `data/` (gitignored).
  - To rebuild it on a new machine: download the paper (RHS Occasional Papers from the RHS Lindley Library, vol. 10, via the Wayback Machine). Save it as `data/sources/elliott-2013-victorian-language-of-flowers.pdf`, then run:
    ```sh
    uv run python tools/extract_elliott_table2.py data/sources/elliott-2013-victorian-language-of-flowers.pdf data/derived/elliott_table2.csv
    uv run python kb/build.py
    ```
  - The meanings themselves come from public-domain 19th-century books (linked in `research/catalogue.yaml`). Rows marked `verified_original = 1` have been checked against those scans, and can eventually be committed independently of Elliott.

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
- Elliott's cross-reference list ("Achillea, see Milfoil", PDF p.98) isn't extracted yet. It belongs in `emblem_name` as synonyms.
- Emblem parsing (colour, part, state) is heuristic (`parse = 'auto'`) and needs review.
- Several combination members have no meanings of their own yet: `violet-leaves`, plus the particle leaves created by grammar rules.
- Further combination rules need finding in the primary sources; La Tour and the "Flower Language in Bouquets" section of the c.1877 Ward Lock book are likely places.
- Polarity and concept tags still need human review.
