#!/usr/bin/env python3
"""Download the OCR text of every copy in kb/seed/source_copies.yaml.

For Internet Archive items it fetches the hOCR search text plus its page index and
printed page numbers, so a match can be traced to a scan page. Project Gutenberg
texts are fetched as plain UTF-8. Output (gitignored):

    data/source-texts/<copy-id>/text.txt
    data/source-texts/<copy-id>/pages.json   [{"n": 0, "start": 0, "end": 723, "page": "11"}, ...]

    uv run python tools/fetch_source_texts.py
"""
import gzip
import json
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/source-texts"
UA = "language-of-flowers-research/0.1"


def get(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == tries - 1:
                raise
        except urllib.error.URLError:
            # Some Python builds lack the CA bundle that curl uses; fall back to curl.
            out = subprocess.run(["curl", "-sfL", "-A", UA, url], capture_output=True, timeout=180)
            if out.returncode == 0:
                return out.stdout
            if attempt == tries - 1:
                raise
        time.sleep(3)


def djvu_pages(ident):
    """Older IA items have no hOCR; their _djvu.xml holds one OBJECT per page."""
    root = ET.fromstring(get(f"https://archive.org/download/{ident}/{ident}_djvu.xml"))
    texts = []
    for obj in root.iter("OBJECT"):
        lines = [" ".join(w.text or "" for w in line.iter("WORD")) for line in obj.iter("LINE")]
        texts.append("\n".join(lines) + "\n")
    return texts


def fetch_ia(ident, dest):
    base = f"https://archive.org/download/{ident}/{ident}"
    try:
        text = gzip.decompress(get(f"{base}_hocr_searchtext.txt.gz")).decode("utf-8")
        index = json.loads(gzip.decompress(get(f"{base}_hocr_pageindex.json.gz")))
    except urllib.error.HTTPError:
        page_texts = djvu_pages(ident)
        text, index = "", []
        for t in page_texts:
            index.append([len(text), len(text) + len(t)])
            text += t
    try:
        numbers = json.loads(get(f"{base}_page_numbers.json"))["pages"]
    except Exception:
        numbers = []
    pages = []
    for n, entry in enumerate(index):
        printed = numbers[n].get("pageNumber") if n < len(numbers) else None
        pages.append({"n": n, "start": entry[0], "end": entry[1], "page": printed or None})
    (dest / "text.txt").write_text(text, encoding="utf-8")
    (dest / "pages.json").write_text(json.dumps(pages))


def fetch_gutenberg(num, dest):
    text = get(f"https://www.gutenberg.org/cache/epub/{num}/pg{num}.txt").decode("utf-8")
    (dest / "text.txt").write_text(text, encoding="utf-8")
    (dest / "pages.json").write_text(json.dumps([{"n": 0, "start": 0, "end": len(text), "page": None}]))


def fetch_wayback(meta, dest):
    """A transcription preserved in the Wayback Machine: one HTML page per letter."""
    import html as htmlmod
    text, pages = "", []
    for n, name in enumerate(meta["pages"]):
        raw = get(f"http://web.archive.org/web/{meta['timestamp']}id_/{meta['base']}{name}").decode("utf-8", "replace")
        body = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
        body = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</tr>", "\n", body)
        body = htmlmod.unescape(re.sub(r"<[^>]+>", " ", body))
        body = re.sub(r"[ \t]+", " ", body) + "\n"
        pages.append({"n": n, "start": len(text), "end": len(text) + len(body), "page": name})
        text += body
        time.sleep(2)  # be gentle with the Wayback Machine
    (dest / "text.txt").write_text(text, encoding="utf-8")
    (dest / "pages.json").write_text(json.dumps(pages))


def main():
    copies = yaml.safe_load((ROOT / "kb/seed/source_copies.yaml").read_text())
    for source, items in copies.items():
        for c in items:
            dest = OUT / str(c["id"])
            if (dest / "text.txt").exists():
                continue
            dest.mkdir(parents=True, exist_ok=True)
            try:
                if c["kind"] == "wayback":
                    fetch_wayback(c, dest)
                else:
                    (fetch_ia if c["kind"] == "ia" else fetch_gutenberg)(c["id"], dest)
                size = (dest / "text.txt").stat().st_size
                print(f"ok   {source:24} {c['id']} ({size // 1024} KB)", file=sys.stderr)
            except Exception as e:
                print(f"FAIL {source:24} {c['id']}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
