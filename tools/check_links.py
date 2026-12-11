#!/usr/bin/env python3
"""Check every URL in research/*.md.

Uses official metadata APIs where a site blocks plain page requests:
  - archive.org      -> https://archive.org/metadata/<id>
  - HathiTrust       -> catalog Bib API (record number or htid)
Everything else gets a plain GET (title extracted from the HTML).
Sites known to block automation (Cloudflare challenge) are reported as
NEEDS_BROWSER so they can be checked by hand / with a browser agent.

Usage: python3 tools/check_links.py research/*.md > research/link-check.tsv
"""
import concurrent.futures as cf
import html
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "language-of-flowers-link-checker/0.1"
URL_RE = re.compile(r"https?://[^\s>\]\"'`|]+")


def clean_url(u):
    """Strip trailing punctuation, and closing parens that aren't part of the URL."""
    while True:
        u = u.rstrip(".,;:*_")
        if u.endswith(")") and u.count(")") > u.count("("):
            u = u[:-1]
            continue
        return u
TRAIL = ".,;:*_"


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.geturl(), r.read(400_000).decode("utf-8", "replace")


def page_title(body):
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    return html.unescape(m.group(1)).strip().replace("\n", " ")[:150] if m else ""


def check_archive(url):
    m = re.search(r"archive\.org/(?:details|stream|download|embed)/([^/?#]+)", url)
    if not m:
        return check_plain(url)
    ident = urllib.parse.unquote(m.group(1))
    _, _, body = fetch(f"https://archive.org/metadata/{ident}")
    meta = json.loads(body).get("metadata")
    if not meta:
        return "BROKEN", f"no IA item '{ident}'"
    def one(k):
        v = meta.get(k, "")
        return "; ".join(v) if isinstance(v, list) else str(v)
    return "OK", f"{one('title')[:110]} | {one('date') or one('year')} | {one('publisher')[:50]}"


def check_hathi(url):
    m = re.search(r"Record/(\d+)", url)
    if m:
        api = f"https://catalog.hathitrust.org/api/volumes/brief/recordnumber/{m.group(1)}.json"
    else:
        m = re.search(r"[?&]id=([^&#]+)", url) or re.search(r"hdl\.handle\.net/2027/([^?#]+)", url)
        if not m:
            return "NEEDS_BROWSER", "unrecognised HathiTrust URL form"
        api = f"https://catalog.hathitrust.org/api/volumes/brief/htid/{urllib.parse.unquote(m.group(1))}.json"
    _, _, body = fetch(api)
    data = json.loads(body)
    if not data.get("records"):
        return "BROKEN", "no HathiTrust record"
    rec = next(iter(data["records"].values()))
    items = data.get("items", [])
    full = sum(1 for i in items if i.get("usRightsString") == "Full view")
    status = "OK" if full else "LIMITED"
    return status, f"{rec['titles'][0][:110]} | {', '.join(rec.get('publishDates', []))} | {full}/{len(items)} items full view (US)"


def check_plain(url):
    status, final, body = fetch(url)
    title = page_title(body)
    if "Attention Required" in title or "Just a moment" in title:
        return "NEEDS_BROWSER", "Cloudflare challenge"
    return "OK", f"{title}" + (f" (-> {final})" if final.rstrip('/') != url.rstrip('/') else "")


BLOCKED = ("biodiversitylibrary.org/",)  # Cloudflare-challenged for scripts


def check(url):
    host = urllib.parse.urlparse(url).netloc
    try:
        if (host.endswith("biodiversitylibrary.org") and not host.startswith("blog.")) or (
            host == "doi.org" and "/10.5962/bhl." in url
        ):
            return "NEEDS_BROWSER", "BHL blocks automated requests (Cloudflare)"
        if host.endswith("archive.org"):
            return check_archive(url)
        if "hathitrust.org" in host or host == "hdl.handle.net":
            return check_hathi(url)
        return check_plain(url)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            return "NEEDS_BROWSER", f"HTTP {e.code}"
        return "BROKEN", f"HTTP {e.code}"
    except Exception as e:  # timeouts, DNS, bad JSON, SSL quirks
        code = curl_status(url)
        if code == "200":
            return "OK", "reachable via curl (Python request failed)"
        if code in ("401", "403", "429"):
            return "NEEDS_BROWSER", f"HTTP {code}"
        return "ERROR", f"{type(e).__name__}: {e}"[:150]


def curl_status(url):
    """Fallback for sites whose TLS setup trips Python's ssl module."""
    try:
        out = subprocess.run(
            ["curl", "-s", "-L", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "45",
             "-A", UA, url],
            capture_output=True, text=True, timeout=60,
        )
        return out.stdout.strip()
    except Exception:
        return ""


def main(paths):
    found = {}
    for p in paths:
        for line in open(p, encoding="utf-8"):
            for u in URL_RE.findall(line):
                u = clean_url(u)
                if "<" in u or u.endswith("/Record/"):
                    continue
                found.setdefault(u, set()).add(p.split("/")[-1])
    print("status\turl\tdetail\tfiles")
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        results = dict(zip(found, ex.map(check, found)))
    for u in sorted(found, key=lambda u: (results[u][0] == "OK", u)):
        s, d = results[u]
        print(f"{s}\t{u}\t{d}\t{','.join(sorted(found[u]))}")
    counts = {}
    for s, _ in results.values():
        counts[s] = counts.get(s, 0) + 1
    print(f"# {len(found)} urls: {counts}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
