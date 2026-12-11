"""Download plain OCR text for verified language-of-flowers items.

Reads research/manual-link-check-results.tsv (written by the manual browser
check) and saves each item's OCR text to data/ocr/ as
<year>_<short-title>_<site><itemID>.txt. data/ is gitignored, so this script
is how the OCR folder is rebuilt on a new computer:

    uv run python tools/download_ocr.py
    uv run python tools/download_ocr.py --all        # include has_dictionary=unsure
    BHL_API_KEY=... uv run python tools/download_ocr.py

Only rows with status OK or NEW, has_dictionary yes (or unsure with --all) and
an ocr_txt_url are fetched. BHL's website is behind Cloudflare and refuses
scripts, so BHL items are fetched from their Internet Archive mirror (the
"IA <identifier>" noted in the row) and otherwise through BHL's official API
(free key from https://www.biodiversitylibrary.org/getapikey) when BHL_API_KEY
is set. Gallica's text mode (.texteBrut) is an HTML page; its tags are
stripped. The script never tries to get past a challenge page; anything it
can't fetch is reported for a browser session instead.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TSV = ROOT / "research" / "manual-link-check-results.tsv"
DEFAULT_OUT = ROOT / "data" / "ocr"
UA = "language-of-flowers-ocr-fetch/1.0 (research script)"
BHL_ITEM = re.compile(r"biodiversitylibrary\.org/itemtext/(\d+)")
STOP = {"the", "le", "la", "les", "el", "il", "de", "des", "of", "a", "an", "or", "ou", "die", "der", "das"}


def slug(title: str, words: int = 4) -> str:
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    toks = [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP]
    return "-".join(toks[:words]) or "untitled"


def year_of(s: str) -> str:
    m = re.search(r"1[5-9]\d\d", s or "")
    return m.group(0) if m else "undated"


def site_and_id(url: str) -> tuple[str, str]:
    m = BHL_ITEM.search(url)
    if m:
        return "bhl", m.group(1)
    m = re.search(r"gallica\.bnf\.fr/ark:/12148/(\w+)", url)
    if m:
        return "gallica", m.group(1)
    m = re.search(r"archive\.org/download/([^/]+)/", url)
    if m:
        return "ia", m.group(1)
    host = urllib.parse.urlparse(url).netloc.split(".")[-2] if url else "web"
    tail = re.sub(r"[^A-Za-z0-9]+", "", url.rstrip("/").rsplit("/", 1)[-1])[-20:]
    return host, tail


def get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def looks_like_challenge(data: bytes) -> bool:
    head = data[:4000].lower()
    return b"<html" in head and (b"just a moment" in head or b"cf-chl" in head or b"verify you are" in head)


def fetch_ia(identifier: str) -> str:
    meta = json.loads(get(f"https://archive.org/metadata/{identifier}"))
    names = [f["name"] for f in meta.get("files", []) if f["name"].endswith("_djvu.txt")]
    if not names:
        raise RuntimeError(f"no _djvu.txt in IA item {identifier}")
    return get(f"https://archive.org/download/{identifier}/{urllib.parse.quote(names[0])}").decode("utf-8", errors="replace")


def strip_html(page: str) -> str:
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    body = re.sub(r"(?i)<br\s*/?>|</p>", "\n", body)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", body)).strip()


def fetch_bhl(item_id: str, key: str) -> str:
    q = urllib.parse.urlencode({"op": "GetItemMetadata", "id": item_id, "pages": "t", "ocr": "t", "format": "json", "apikey": key})
    data = json.loads(get(f"https://www.biodiversitylibrary.org/api3?{q}", timeout=120))
    if data.get("Status") != "ok":
        raise RuntimeError(data.get("ErrorMessage") or "BHL API error")
    pages = data["Result"][0].get("Pages") or []
    return "\n\n".join((p.get("OcrText") or "").strip() for p in pages)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("tsv", nargs="?", type=Path, default=DEFAULT_TSV)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--all", action="store_true", help="also fetch has_dictionary=unsure")
    ap.add_argument("--force", action="store_true", help="re-download files that exist")
    args = ap.parse_args()

    key = os.environ.get("BHL_API_KEY", "")
    args.out.mkdir(parents=True, exist_ok=True)
    want = {"yes", "unsure"} if args.all else {"yes"}
    done, skipped, failed = [], [], []

    with args.tsv.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    for row in rows:
        url = (row.get("ocr_txt_url") or "").strip()
        if row.get("status") not in {"OK", "NEW"} or row.get("has_dictionary") not in want or not url:
            continue
        site, ident = site_and_id(url)
        name = f"{year_of(row.get('year', ''))}_{slug(row.get('title', ''))}_{site}{ident}.txt"
        dest = args.out / name
        if dest.exists() and not args.force:
            done.append(f"{name} (already there)")
            continue
        try:
            ia = re.search(r"\bIA ([A-Za-z0-9._-]+)", row.get("notes", ""))
            if site == "bhl":
                if ia:
                    text = fetch_ia(ia.group(1))
                elif key:
                    text = fetch_bhl(ident, key)
                else:
                    skipped.append(f"{name}: no IA mirror noted and no BHL_API_KEY ({url})")
                    continue
            else:
                data = get(url)
                if looks_like_challenge(data):
                    skipped.append(f"{name}: bot challenge, open in a browser ({url})")
                    continue
                text = data.decode("utf-8", errors="replace")
                if url.endswith(".texteBrut"):
                    text = strip_html(text)
            dest.write_text(text, encoding="utf-8")
            done.append(f"{name} ({len(text):,} chars)")
        except (urllib.error.URLError, RuntimeError, OSError, ValueError, KeyError, IndexError) as e:
            failed.append(f"{name}: {e} ({url})")
        time.sleep(1.5)

    for label, items in (("Saved", done), ("Skipped", skipped), ("Failed", failed)):
        print(f"{label}: {len(items)}")
        for i in items:
            print(f"  {i}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
