#!/usr/bin/env python3
"""Write Claude Desktop prompts for checking, by eye, the meaning claims that
tools/verify_meanings.py could not verify (status probable / not-found), and read the
answers back into kb/data/meanings_manual.csv.

The prompts quote Elliott 2013's claims, which are in copyright, so they are written to
data/derived/meaning-review/ (gitignored) and never committed. The verdicts file holds only
claim keys and what the original book prints.

    uv run python tools/make_meaning_review.py            # write batch-NN.md prompts
    uv run python tools/make_meaning_review.py --apply    # read results/*.tsv into the verdicts file
"""
import argparse
import csv
import sys
import urllib.parse
from collections import defaultdict
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/derived/meaning-review"
BATCH = 40
FIELDS = ["claim_key", "verdict", "name_as_printed", "text_as_printed", "copy", "scan_page", "printed_page",
          "url", "note"]
MANUAL_FIELDS = ["claim_key", "emblem_id", "source_id", "verdict", "name_as_printed", "text_as_printed", "copy",
                 "scan_page", "printed_page", "url", "checked_by", "checked_on", "note"]

INTRO = """# Check language-of-flowers meanings against the original books (batch {n} of {total})

You are helping verify a database of Victorian "language of flowers" meanings. Each row below is a
claim that a 19th-century book gives a flower a certain meaning. An automatic search of the book's OCR
text could not confirm it, usually because the OCR is poor, the book prints the plant under another
name, or the meaning sits in a paragraph rather than a list. Please check each claim by looking at the
scanned book in the browser.

## How to check

- Use only the copy linked in the row: it is the edition the claim refers to. **Best guess** opens the
  scan page the automatic search thought most likely (it may be wrong). **Search** opens a search inside
  the book for the meaning or the plant name.
- On archive.org, read the page image, not only the OCR text. Look in the book's dictionary (flower to
  meaning) and, if the book has one, its reverse list (meaning to flower). For essay-style books (Ingram's
  *Flora Symbolica*), the meaning is often in the text or a heading of the plant's section.
- The plant may be printed under another common name or an old spelling (e.g. Clematis as "Virgin's
  Bower", Mimosa as "Sensitive Plant"). That still counts.
- Don't work around blocked pages or CAPTCHAs. If a page won't load, mark the row `unclear` and say so.

## Verdicts

- `yes`: the book gives this meaning for this plant (exact wording, or trivially different punctuation or
  capitals).
- `variant`: the book gives a clearly related meaning with different wording, or under a variety of the
  plant. Put the printed wording in text_as_printed.
- `no`: you found the plant's entry (or searched the book thoroughly) and this meaning is not there.
- `unclear`: you couldn't tell.

## Reply format

Reply with one TSV code block, with this header and one line per claim, in the order given:

```
{header}
```

- name_as_printed / text_as_printed: exactly as printed (keep old spellings; ſ can be written s).
- copy: the archive.org identifier, gutenberg id or wayback id you used (as in the row).
- scan_page: the archive.org page number in the URL (the n in /page/nNN), if any.
- printed_page: the page number printed on the page, if visible.
- url: the URL of the page where you found it (or checked), including /page/nNN for archive.org.
- note: anything useful (e.g. "in reverse list", "printed under Red Pink", "page won't load").

Leave fields empty rather than guessing. Save the reply as `data/derived/meaning-review/results/batch-{n:02d}.tsv`
(or paste it back into Claude Code).

## Claims

| claim_key | source | plant (headword) | claimed meaning | copy | best guess | search |
|---|---|---|---|---|---|---|
"""


def links(r, meta):
    """(best guess page, search) links for one claim."""
    kind = meta.get("kind")
    best = r["url"] if r["url"] else ""
    if kind == "ia":
        q = urllib.parse.quote(f'"{r["text"][:40]}"')
        search = f"https://archive.org/details/{meta['id']}?q={q}"
    elif kind == "gutenberg":
        search = f"https://www.gutenberg.org/ebooks/{meta['id']}.html.images"
    elif kind == "wayback":
        letter = r["headword"][:1].lower()
        search = f"http://web.archive.org/web/{meta['timestamp']}/{meta['base']}{letter}.html"
    elif kind == "pdf":
        search = meta["url"]
    else:
        search = ""
    return best, search


def write_prompts():
    copies = yaml.safe_load((ROOT / "kb/seed/source_copies.yaml").read_text())
    done = set()
    manual = ROOT / "kb/data/meanings_manual.csv"
    if manual.exists():
        done = {r["claim_key"] for r in csv.DictReader(open(manual, encoding="utf-8")) if r["verdict"] != "unclear"}
    rows = [r for r in csv.DictReader(open(ROOT / "data/derived/verification.csv", encoding="utf-8"))
            if r["status"] in ("probable", "not-found") and r["claim_key"] not in done]
    by_source = defaultdict(list)
    for r in rows:
        by_source[r["source_id"]].append(r)
    batches = []
    for sid in sorted(by_source, key=lambda s: -len(by_source[s])):
        items = by_source[sid]
        for i in range(0, len(items), BATCH):
            batches.append(items[i:i + BATCH])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results").mkdir(exist_ok=True)
    for old in OUT.glob("batch-*.md"):
        old.unlink()
    for n, batch in enumerate(batches, 1):
        lines = [INTRO.format(n=n, total=len(batches), header="\t".join(FIELDS))]
        for r in batch:
            meta = next((c for c in copies[r["source_id"]] if str(c["id"]) == r["copy"]), copies[r["source_id"]][0])
            best, search = links(r, meta)
            lines.append(f"| {r['claim_key']} | {r['source_id']} | {r['headword']} | {r['text']} | {meta['id']} "
                         f"| {best} | {search} |")
        (OUT / f"batch-{n:02d}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} claims in {len(batches)} batches -> {OUT}", file=sys.stderr)


def apply_results():
    claims = {r["claim_key"]: r for r in csv.DictReader(open(ROOT / "data/derived/verification.csv", encoding="utf-8"))}
    path = ROOT / "kb/data/meanings_manual.csv"
    existing = {r["claim_key"]: r for r in csv.DictReader(open(path, encoding="utf-8"))} if path.exists() else {}
    added = defaultdict(int)
    for f in sorted((OUT / "results").glob("*.tsv")):
        text = f.read_text(encoding="utf-8").replace("```tsv", "").replace("```", "").strip()
        for r in csv.DictReader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
            key = (r.get("claim_key") or "").strip()
            verdict = (r.get("verdict") or "").strip().lower()
            if key not in claims or verdict not in ("yes", "variant", "no", "unclear"):
                added["skipped"] += 1
                continue
            c = claims[key]
            existing[key] = {"claim_key": key, "emblem_id": c["emblem_id"], "source_id": c["source_id"],
                             "verdict": verdict, **{k: (r.get(k) or "").strip() for k in
                                                    ("name_as_printed", "text_as_printed", "copy", "scan_page",
                                                     "printed_page", "url", "note")},
                             "checked_by": "Claude Desktop (browser)", "checked_on": date.today().isoformat()}
            added[verdict] += 1
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANUAL_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(existing.values(), key=lambda r: (r["source_id"], r["emblem_id"])))
    print(dict(added), f"-> {path} ({len(existing)} verdicts)", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    (apply_results if ap.parse_args().apply else write_prompts)()
