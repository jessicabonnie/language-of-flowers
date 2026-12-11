#!/usr/bin/env python3
"""Look up common names (fr, en, de) for each taxon in Elliott's identifications via
the Wikidata SPARQL endpoint, so sources that print French or older English names
(Aigremoine, Moonwort) can be matched to the table's headwords.

    uv run python tools/fetch_wikidata_names.py   # -> data/derived/wikidata_names.csv
"""
import csv
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "language-of-flowers-research/0.1 (research script)"
QUERY = """
SELECT ?name ?label ?lang WHERE {
  VALUES ?name { %s }
  ?item wdt:P225 ?name .
  { ?item rdfs:label ?label } UNION { ?item skos:altLabel ?label } UNION { ?item wdt:P1843 ?label }
  BIND(LANG(?label) AS ?lang)
  FILTER(?lang IN ("fr", "en", "de"))
}"""


def taxa(identification):
    """'Robinia pseudacacia' / 'Convolvulus arvensis or tricolor?' / 'Viburnum spp. & cvs'."""
    names = set()
    for genus, species in re.findall(r"\b([A-Z][a-z]+)(?:\s+([a-z][a-z-]+))?", identification):
        if species and species not in ("spp", "cvs", "or", "now", "a", "mistake", "several", "and"):
            names.add(f"{genus} {species}")
        names.add(genus)
    return names


def sparql(names):
    values = " ".join(json.dumps(n) for n in names)
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode(
        {"query": QUERY % values, "format": "json"})
    out = subprocess.run(["curl", "-sf", "-A", UA, url], capture_output=True, timeout=120)
    if out.returncode:
        raise RuntimeError(f"curl exit {out.returncode}")
    return json.loads(out.stdout)["results"]["bindings"]


def main():
    rows = csv.DictReader(open(ROOT / "data/derived/elliott_table2.csv", encoding="utf-8"))
    all_names = sorted({t for r in rows for t in taxa(r["elliott_identification"])})
    found = []
    for i in range(0, len(all_names), 60):
        batch = all_names[i:i + 60]
        for b in sparql(batch):
            found.append({"taxon": b["name"]["value"], "lang": b["lang"]["value"], "name": b["label"]["value"]})
        time.sleep(1)
    out = ROOT / "data/derived/wikidata_names.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["taxon", "lang", "name"])
        w.writeheader()
        w.writerows({k: v for k, v in r.items()} for r in {tuple(d.items()): d for d in found}.values())
    print(f"{len(all_names)} taxa queried, {len(found)} names -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
