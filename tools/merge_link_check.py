#!/usr/bin/env python3
"""Fold the browser link-check results (research/manual-link-check-results.tsv) into
research/catalogue.yaml.

- OK / BROKEN / BLOCKED rows update the matching copy's `verified` and `check_note`.
- NEW rows whose notes say "Catalogue: matches `<id>`" are added as copies of that work
  (to the edition with the same year, or a new edition).
- Other NEW rows are written to research/link-check-unmatched.tsv for review.

The YAML is rewritten in the catalogue's own style (double-quoted strings), so an
unchanged file round-trips byte for byte.

    uv run python tools/merge_link_check.py
"""
import csv
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "research/catalogue.yaml"
TSV = ROOT / "research/manual-link-check-results.tsv"
TODAY = date.today().isoformat()
REPOS = {"www.europeana.eu": "Europeana", "catalog.hathitrust.org": "HathiTrust",
         "babel.hathitrust.org": "HathiTrust", "www.biodiversitylibrary.org": "Biodiversity Heritage Library",
         "doi.org": "Biodiversity Heritage Library", "books.google.com": "Google Books",
         "archive.org": "Internet Archive", "gallica.bnf.fr": "Gallica (BnF)"}


class Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


Dumper.add_representer(str, lambda d, v: d.represent_scalar("tag:yaml.org,2002:str", v, style='"'))


def save(works, header):
    out = yaml.dump(works, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=10**6, indent=2)
    out = re.sub(r'^( *(?:- )?)"([a-z_]+)":', r"\1\2:", out, flags=re.M)
    CAT.write_text(header + out, encoding="utf-8")


def norm_url(u):
    """Compare URLs without scheme, 'www.' or a trailing slash."""
    u = re.sub(r"^https?://(www\.)?", "", u.strip())
    return u.rstrip("/")


def year_digits(y):
    m = re.search(r"\d{4}", y or "")
    return m.group() if m else None


def main():
    text = CAT.read_text(encoding="utf-8")
    header = "".join(l for l in text.splitlines(True) if l.startswith("#"))
    works = yaml.safe_load(text)
    by_id = {w["id"]: w for w in works}
    copies_by_url = {}
    for w in works:
        for e in w.get("editions", []):
            for c in e.get("copies", []):
                copies_by_url.setdefault(norm_url(c["url"]), []).append(c)
        for c in w.get("links", []) or []:
            if isinstance(c, dict) and c.get("url"):
                copies_by_url.setdefault(norm_url(c["url"]), []).append(c)

    rows = list(csv.DictReader(open(TSV, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    stats = {"status-updated": 0, "status-unmatched": 0, "copies-added": 0, "already-present": 0,
             "unmatched-new": 0}
    unmatched = []
    for r in rows:
        url = r["url"].strip()
        key = norm_url(url)
        note = f"browser check {TODAY}: {r['status']}" + (f"; {r['notes']}" if r["notes"] else "")
        if r["status"] in ("OK", "BROKEN", "BLOCKED"):
            hits = copies_by_url.get(key, [])
            if not hits and "Godey" in r["title"] and "Part 2 check" in r["notes"]:
                # Issues checked for the 1868 floral dictionary series (prompt Part 2).
                work = by_id["godeys-language-of-flowers-alphabetically-arranged"]
                ed = work["editions"][0]
                c = {"repository": "Internet Archive", "url": url, "format": "scans+ocr", "verified": True,
                     "holding_library": None, "check_note": f"{r['title']}. {note}"[:300]}
                ed.setdefault("copies", []).append(c)
                copies_by_url.setdefault(key, []).append(c)
                hits = [c]
            for c in hits:
                if "verified" in c or "repository" in c:
                    c["verified"] = {"OK": True, "BROKEN": False, "BLOCKED": c.get("verified", "unknown")}[r["status"]]
                c["check_note"] = note[:300]
                if r["status"] == "OK" and r["holding_library"] and not c.get("holding_library"):
                    c["holding_library"] = r["holding_library"]
            stats["status-updated" if hits else "status-unmatched"] += 1
            continue
        if r["status"] != "NEW":
            continue
        if key in copies_by_url:
            stats["already-present"] += 1
            continue
        m = re.search(r"matches `([^`]+)`", r["notes"])
        if not m or m.group(1) not in by_id:
            unmatched.append(r)
            stats["unmatched-new"] += 1
            continue
        work = by_id[m.group(1)]
        host = urllib.parse.urlparse(url).netloc
        copy = {"repository": REPOS.get(host, host), "url": url,
                "format": "scans+ocr" if r["ocr_txt_url"] else "scans",
                "verified": True, "holding_library": r["holding_library"] or None,
                "check_note": f"found in browser sweep {TODAY}" + (f"; PDF {r['pdf_url']}" if r["pdf_url"] else "")}
        y = year_digits(r["year"])
        target = next((e for e in work.get("editions", []) if y and year_digits(e.get("year")) == y), None)
        if target is None:
            target = {"year": r["year"] or "undated", "place": None, "publisher": r["publisher"] or None,
                      "note": f"added from browser sweep {TODAY}", "copies": []}
            work.setdefault("editions", []).append(target)
        target.setdefault("copies", []).append(copy)
        copies_by_url.setdefault(key, []).append(copy)
        if "browser-sweep" not in work.get("sources", []):
            work.setdefault("sources", []).append("manual-link-check-results.tsv")
            work["sources"] = list(dict.fromkeys(work["sources"]))
        stats["copies-added"] += 1

    save(works, header)
    with open(ROOT / "research/link-check-unmatched.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", quoting=csv.QUOTE_NONE,
                           escapechar="\\")
        w.writeheader()
        w.writerows(unmatched)
    print(stats, file=sys.stderr)


if __name__ == "__main__":
    main()
