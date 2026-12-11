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


def djvu_rows(ident):
    """Rebuild printed rows from word coordinates, for pages set in columns (e.g. La Tour's
    dictionary: sentiment | flower). Lines whose vertical centres align are joined left to
    right, so each meaning sits beside its flower in the text."""
    root = ET.fromstring(get(f"https://archive.org/download/{ident}/{ident}_djvu.xml"))
    pages = []
    for obj in root.iter("OBJECT"):
        lines = []
        for line in obj.iter("LINE"):
            words = [w for w in line.iter("WORD") if w.get("coords")]
            if not words:
                continue
            cs = [list(map(int, w.get("coords").split(",")[:4])) for w in words]
            x0 = min(c[0] for c in cs)
            y_bottom = max(c[1] for c in cs)
            y_top = min(c[3] for c in cs)
            lines.append({"x0": x0, "yc": (y_top + y_bottom) / 2, "h": max(1, y_bottom - y_top),
                          "text": " ".join(w.text or "" for w in words)})
        lines.sort(key=lambda l: l["yc"])
        rows = []
        for ln in lines:
            if rows and abs(rows[-1][-1]["yc"] - ln["yc"]) < 0.6 * ln["h"]:
                rows[-1].append(ln)
            else:
                rows.append([ln])
        pages.append("\n".join(" | ".join(l["text"] for l in sorted(r, key=lambda l: l["x0"])) for r in rows) + "\n")
    return pages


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


def fetch_pdf(meta, dest):
    """A PDF saved by hand in data/sources/ (e.g. a Google Books download), using its text layer."""
    import pdfplumber
    text, pages = "", []
    with pdfplumber.open(ROOT / meta["path"]) as pdf:
        for n, page in enumerate(pdf.pages):
            t = (page.extract_text() or "") + "\n"
            m = re.match(r"\s*(\d{1,3})\b|.*?\b(\d{1,3})\s*$", t.split("\n")[0])
            printed = (m.group(1) or m.group(2)) if m else None
            pages.append({"n": n, "start": len(text), "end": len(text) + len(t), "page": printed})
            text += t
    (dest / "text.txt").write_text(text, encoding="utf-8")
    (dest / "pages.json").write_text(json.dumps(pages))


def main():
    copies = yaml.safe_load((ROOT / "kb/seed/source_copies.yaml").read_text())
    for source, items in copies.items():
        for c in items:
            dest = OUT / str(c["id"])
            if c["kind"] == "pdf" and not (ROOT / c["path"]).exists():
                print(f"MISSING {source:21} {c['path']}: download it by hand from {c['url']} (see DATA.md)",
                      file=sys.stderr)
                continue
            if not (dest / "text.txt").exists():
                fetch_one(source, c, dest)
            if (c.get("layout") == "columns" and (dest / "text.txt").exists()
                    and not (dest / "rows.txt").exists()):
                build_rows(source, c, dest)


def build_rows(source, c, dest):
    """Rows rebuilt from word coordinates, for copies set in columns (layout: columns)."""
    texts, index, text = djvu_rows(c["id"]), [], ""
    for t in texts:
        index.append({"n": len(index), "start": len(text), "end": len(text) + len(t), "page": None})
        text += t
    pages = json.loads((dest / "pages.json").read_text())
    for i, e in enumerate(index):  # carry printed page numbers over
        e["page"] = pages[i]["page"] if i < len(pages) else None
    (dest / "rows.txt").write_text(text, encoding="utf-8")
    (dest / "rows_pages.json").write_text(json.dumps(index))
    print(f"rows {source:24} {c['id']}", file=sys.stderr)


def fetch_one(source, c, dest):
    dest.mkdir(parents=True, exist_ok=True)
    try:
        if c["kind"] == "wayback":
            fetch_wayback(c, dest)
        elif c["kind"] == "pdf":
            fetch_pdf(c, dest)
        else:
            (fetch_ia if c["kind"] == "ia" else fetch_gutenberg)(c["id"], dest)
        size = (dest / "text.txt").stat().st_size
        print(f"ok   {source:24} {c['id']} ({size // 1024} KB)", file=sys.stderr)
    except Exception as e:
        print(f"FAIL {source:24} {c['id']}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
