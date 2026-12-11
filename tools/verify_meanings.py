#!/usr/bin/env python3
"""Verify each (headword, source, meaning) row of Elliott (2013) Table 2 against the
OCR text of the original source, so the knowledge base can cite the public-domain
originals directly instead of Elliott's compilation.

For every row, it looks in each digitized copy of that source (kb/seed/source_copies.yaml,
fetched by tools/fetch_source_texts.py) for an occurrence of the plant name with the
meaning close by, using fuzzy matching that tolerates OCR errors, missing accents and
the long s (ſ, often read as f) of early books.

Outputs:
  kb/data/meanings_verified.csv     committed: rows attested in an original (score >= 90),
                                    with the copy, scan page and a link to it
  data/derived/verification.csv     local: every row with its best score (for review)

    uv run --group data python tools/verify_meanings.py
"""
import csv
import hashlib
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import yaml
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from kb.build import slug, split_qualifiers  # noqa: E402

VERIFIED, PROBABLE = 90, 75
STOP = {"of", "the", "or", "and", "a", "an", "de", "du", "des", "la", "le", "les", "sprig", "as",
        "en", "with", "placed", "over", "in", "by", "et", "ou", "flower", "flowers", "plant"}


def normalise(raw):
    """Lower-case, strip accents, collapse ſ/s→f, undo hyphenation. Returns (text, index map)."""
    out, idx = [], []
    prev_space = True
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        # Hyphenated line break: "en- deavour" / "en-\ndeavour" -> "endeavour"
        if ch in "-¬" and i + 1 < n and raw[i + 1] in " \n" and out and out[-1].isalpha():
            j = i + 1
            while j < n and raw[j] in " \n":
                j += 1
            if j < n and raw[j].isalpha() and raw[j].islower():
                i = j
                continue
        base = unicodedata.normalize("NFKD", ch)
        base = "".join(c for c in base if not unicodedata.combining(c)).lower()
        for c in base:
            if c in "ſs":
                c = "f"
            if c.isalnum():
                out.append(c)
                idx.append(i)
                prev_space = False
            elif not prev_space:
                out.append(" ")
                idx.append(i)
                prev_space = True
        i += 1
    return "".join(out), idx


def norm_phrase(s):
    return normalise(s)[0].strip()


def tokens(name):
    return [t for t in norm_phrase(re.sub(r"\[.*?\]", "", name)).split() if t not in STOP and len(t) > 1]


def parse_claims(text):
    """Split an Elliott cell into (alias, meaning) claims.

    'Sourness of temper; as Barberry tree, Sharpness'
        -> [(None, 'Sourness of temper'), ('Barberry tree', 'Sharpness')]
    'Separation, as Ash-leaved trumpet flower; or, as Trumpetflower, Fame'
        -> [('Ash-leaved trumpet flower', 'Separation'), ('Trumpetflower', 'Fame')]
    'Flame. I burn' -> [(None, 'Flame'), (None, 'I burn')]
    """
    base_alias = None
    m = re.search(r"\((?:also )?as ([^)]+)\)", text)
    if m:
        base_alias, text = m.group(1).strip(), text.replace(m.group(0), "").strip()
    claims = []
    for seg in re.split(r";\s*", text):
        seg = re.sub(r"^(?:or|and|also)[,]?\s+", "", seg.strip(" ,;"))
        if not seg:
            continue
        alias = base_alias
        mm = re.match(r"(?:also\s+)?as ([^,:]+)[,:]\s*(.+)", seg)
        if mm:
            alias, seg = mm.group(1).strip(), mm.group(2).strip()
        mm = re.match(r"(.+?),\s*(?:also\s+)?as (.+)$", seg)
        if mm:
            seg, alias = mm.group(1).strip(), mm.group(2).strip()
        # Several sentiments printed together: 'Coldness. Indifference', 'Abuse not, Impatience'
        for sub in re.split(r"(?<=[a-z])[.,]\s+(?=[A-Z])", seg):
            sub = sub.strip(" .,")
            if len(sub) > 1:
                claims.append((alias, sub))
    return claims


MANUAL = ROOT / "kb/data/meanings_manual.csv"


def claim_key(emblem_id, source_id, claim):
    """Stable id for one claim, so verdicts can be committed without Elliott's wording."""
    return hashlib.sha1(f"{emblem_id}|{source_id}|{claim}".encode()).hexdigest()[:12]


def load_manual():
    """Verdicts checked by eye against the scans (kb/data/meanings_manual.csv):
    yes = printed as claimed; variant = printed with different wording (text_as_printed);
    no = not in this source; unclear = ignored.
    A `yes` with no text_as_printed keeps the claim's wording."""
    if not MANUAL.exists():
        return {}
    return {r["claim_key"]: r for r in csv.DictReader(open(MANUAL, encoding="utf-8"))}


def load_common_names():
    """Common names by taxon and language from Wikidata (tools/fetch_wikidata_names.py)."""
    path = ROOT / "data/derived/wikidata_names.csv"
    names = defaultdict(lambda: defaultdict(set))
    if path.exists():
        for r in csv.DictReader(open(path, encoding="utf-8")):
            names[r["taxon"]][r["lang"]].add(r["name"])
    return names


def load_synonyms(rows):
    """Names that refer to the same plant: Elliott's cross-references, plus headwords
    that share his Latin identification."""
    syn = defaultdict(set)
    by_latin = defaultdict(set)
    for r in rows:
        if r["elliott_identification"]:
            by_latin[r["elliott_identification"]].add(r["headword"])
    for heads in by_latin.values():
        for h in heads:
            syn[slug(h)] |= heads - {h}
    refs = ROOT / "data/derived/elliott_crossrefs.csv"
    if refs.exists():
        heads = {slug(r["headword"]): r["headword"] for r in rows}
        for ref in csv.DictReader(open(refs, encoding="utf-8")):
            target = slug(ref["see"])
            if target in heads:
                syn[target].add(ref["name"])
            # also by first word, e.g. 'Centaury' -> 'Centaurea'
            for h_slug, h in heads.items():
                if fuzz.ratio(h_slug, target) >= 85 and h_slug != target:
                    syn[h_slug].add(ref["name"])
    return syn


def name_in(tok, window):
    """A name token occurs in the window: as a word prefix, joined across a space
    ('corn cockle'), or with a small OCR/spelling difference."""
    if re.search(rf"\b{re.escape(tok)}", window) or tok in window.replace(" ", ""):
        return True
    if len(tok) >= 5:
        return any(fuzz.ratio(tok, w) >= 90 for w in window.split() if abs(len(w) - len(tok)) <= 2)
    return False


class Copy:
    def __init__(self, meta, variant="text"):
        self.meta = meta
        d = ROOT / "data/source-texts" / str(meta["id"])
        raw = (d / f"{variant}.txt").read_text(encoding="utf-8")
        self.pages = json.loads((d / ("pages.json" if variant == "text" else "rows_pages.json")).read_text())
        self.text, self.idx = normalise(raw)
        self.nospace = bool(meta.get("nospace"))
        if self.nospace:  # text layer without word spaces: match on letters only
            keep = [k for k, ch in enumerate(self.text) if ch != " "]
            self.text = "".join(self.text[k] for k in keep)
            self.idx = [self.idx[k] for k in keep]
        self.raw = raw
        self.word_pos = defaultdict(list)
        words = list(re.finditer(r"[a-z0-9]+", self.text))
        for k, m in enumerate(words):
            self.word_pos[m.group()].append(m.start())
            if k + 1 < len(words):  # 'corn cockle' is also findable as 'corncockle'
                self.word_pos[m.group() + words[k + 1].group()].append(m.start())

    def page_of(self, norm_pos):
        raw_pos = self.idx[min(norm_pos, len(self.idx) - 1)]
        for p in self.pages:
            if p["start"] <= raw_pos < p["end"]:
                return p
        return None

    def url(self, page):
        if self.meta["kind"] == "pdf":
            return self.meta["url"] + (f"&pg=PA{page['page']}" if page and page.get("page") else "")
        if self.meta["kind"] == "gutenberg":
            return f"https://www.gutenberg.org/ebooks/{self.meta['id']}"
        if self.meta["kind"] == "wayback":
            return (f"http://web.archive.org/web/{self.meta['timestamp']}/{self.meta['base']}"
                    f"{page['page'] if page else ''}")
        return f"https://archive.org/details/{self.meta['id']}/page/n{page['n']}/mode/1up" if page else \
            f"https://archive.org/details/{self.meta['id']}"

    def find(self, name_toks, meaning):
        """Best fuzzy score for `meaning` near an occurrence of all the name tokens."""
        if self.nospace:
            return self.find_nospace(name_toks, meaning.replace(" ", ""))
        anchor = max(name_toks, key=len)
        best = (0, None, "")
        for pos in self.word_pos.get(anchor, []):
            lo, hi = max(0, pos - 160), pos + len(anchor) + 220
            window = self.text[lo:hi]
            if not all(name_in(t, window) for t in name_toks):
                continue
            # Short sentiments ("Love") must sit right next to the name.
            if len(meaning) < 12:
                lo, hi = max(0, pos - 60), pos + len(anchor) + 80
                window = self.text[lo:hi]
            al = fuzz.partial_ratio_alignment(meaning, window, score_cutoff=best[0])
            if not al or al.score <= best[0]:
                continue
            at = lo + al.dest_start
            end = lo + al.dest_end
            # Gap between the name and the meaning: dictionary entries print them side by
            # side, so a short meaning further away probably belongs to another entry.
            gap = at - (pos + len(anchor)) if at >= pos else pos - end
            if gap > (40 if len(meaning) < 15 else 150):
                continue
            best = (al.score, at, window[max(0, al.dest_start - 60): al.dest_end + 20])
        return best

    def find_nospace(self, name_toks, meaning):
        anchor = max(name_toks, key=len)
        best = (0, None, "")
        for m in re.finditer(re.escape(anchor), self.text):
            pos = m.start()
            lo, hi = max(0, pos - 100), pos + len(anchor) + 140
            window = self.text[lo:hi]
            if not all(t in window for t in name_toks):
                continue
            al = fuzz.partial_ratio_alignment(meaning, window, score_cutoff=best[0])
            if not al or al.score <= best[0]:
                continue
            at, end = lo + al.dest_start, lo + al.dest_end
            gap = at - (pos + len(anchor)) if at >= pos else pos - end
            if gap > (25 if len(meaning) < 12 else 100):
                continue
            best = (al.score, at, window[max(0, al.dest_start - 40): al.dest_end + 15])
        return best

    def find_by_meaning(self, meaning, name_hints):
        """Second pass: locate the meaning first, then read the name printed beside it.

        Returns (score, pos, printed_context, name_similarity). Used when the source
        prints the plant under a different name than Elliott's headword (e.g. 'Crab
        blossom' for 'Apple, crab')."""
        if len(meaning) < 4:
            return 0, None, "", 0, 0
        if self.nospace:
            meaning = meaning.replace(" ", "")
            hits = [m.start() for m in re.finditer(re.escape(meaning), self.text)]
            best = (0, None, "", 0)
            for pos in hits[:40]:
                near = self.text[max(0, pos - 30): pos] + " " + self.text[pos + len(meaning): pos + len(meaning) + 30]
                sim = max((fuzz.partial_ratio(h, near) for h in name_hints if len(h) >= 5), default=0)
                if sim > best[3]:
                    best = (100, pos, self.text[max(0, pos - 50): pos + len(meaning) + 30], sim)
            if hits and best[1] is None:
                best = (100, hits[0], self.text[max(0, hits[0] - 50): hits[0] + len(meaning) + 30], 0)
            return best + (len(hits),)
        hits = [m.start() for m in re.finditer(rf"\b{re.escape(meaning)}\b", self.text)]
        best = (0, None, "", 0)
        for pos in hits[:40]:
            ctx = self.text[max(0, pos - 70): pos + len(meaning) + 70]
            near = self.text[max(0, pos - 40): pos] + " " + self.text[pos + len(meaning): pos + len(meaning) + 40]
            words = [w for w in re.findall(r"[a-z]{4,}", near) if w not in meaning.split()]
            sim = max((fuzz.ratio(h, w) for h in name_hints for w in words
                       if abs(len(h) - len(w)) <= max(2, len(h) // 3)), default=0)
            if sim > best[3]:
                best = (100, pos, ctx, sim)
        if hits and best[1] is None:
            pos = hits[0]
            best = (100, pos, self.text[max(0, pos - 70): pos + len(meaning) + 70], 0)
        best = best + (len(hits),)
        return best


def main():
    copies_meta = yaml.safe_load((ROOT / "kb/seed/source_copies.yaml").read_text())
    sources = {s["short_name"]: s["id"] for s in yaml.safe_load((ROOT / "kb/seed/sources.yaml").read_text())}
    copies = {}
    for sid, metas in copies_meta.items():
        for m in metas:
            d = ROOT / "data/source-texts" / str(m["id"])
            if (d / "text.txt").exists():
                copies.setdefault(sid, []).append(Copy(m))
            if (d / "rows.txt").exists():  # column pages rebuilt as rows
                copies.setdefault(sid, []).append(Copy(m, "rows"))

    rows = list(csv.DictReader(open(ROOT / "data/derived/elliott_table2.csv", encoding="utf-8")))
    synonyms = load_synonyms(rows)
    manual = load_manual()
    common = load_common_names()
    from fetch_wikidata_names import taxa  # noqa: E402
    lang_of = {s["id"]: s["language"] for s in yaml.safe_load((ROOT / "kb/seed/sources.yaml").read_text())}
    report, verified = [], []
    for r in rows:
        sid = sources[r["source"]]
        text, qualifier = split_qualifiers(r["meaning"])
        cell_aliases = [a.strip(" “”\"") for a in re.findall(r"\bas ([A-Z][^,;\]]+)", qualifier or "")]
        genus = [g for g in norm_phrase(r["elliott_identification"]).split()[:1] if len(g) > 3]
        for alias, claim in parse_claims(text):
            claim_n = norm_phrase(claim)
            vernacular = set()
            for taxon in taxa(r["elliott_identification"]):
                for nm in common[taxon][lang_of[sid]]:
                    vernacular.add(nm)
                    vernacular.add(nm.split()[0])  # 'Aigremoine eupatoire' is printed 'Aigremoine'
            names = [alias] if alias else (cell_aliases + [r["headword"]] + sorted(synonyms[slug(r["headword"])])
                                           + sorted(vernacular))
            name_toks = [t for t in (tokens(n) for n in names) if t]
            best, method = {"score": 0}, ""
            for cp in copies.get(sid, []):
                for toks in name_toks:
                    score, at, ctx = cp.find(toks, claim_n)
                    if score > best["score"]:
                        best = {"score": score, "copy": cp, "page": cp.page_of(at), "context": ctx,
                                "name": " ".join(toks)}
                        method = "name+meaning"
            if best["score"] < VERIFIED:
                # Second pass: meaning first, then the printed name beside it. Accept when
                # that name resembles one of ours or Elliott's genus (acanthe/acanthus), or
                # when a long sentiment occurs only once in the book.
                hints = [t for toks in name_toks for t in toks if len(t) > 3] + genus
                for cp in copies.get(sid, []):
                    score, at, ctx, sim, n_hits = cp.find_by_meaning(claim_n, hints)
                    if not at:
                        continue
                    if sim >= 85 or (len(claim_n) >= 25 and n_hits == 1):
                        s2 = VERIFIED if sim >= 85 else PROBABLE + 5
                        if s2 > best["score"]:
                            best = {"score": s2, "copy": cp, "page": cp.page_of(at), "context": ctx}
                            method = f"meaning-first (name similarity {round(sim)})"
            status = ("verified" if best["score"] >= VERIFIED else
                      "probable" if best["score"] >= PROBABLE else
                      "no-copy" if not copies.get(sid) else "not-found")
            cp, page = best.get("copy"), best.get("page")
            rec = {
                "emblem_id": slug(r["headword"]), "headword": r["headword"], "source_id": sid,
                "name_as_printed": alias or "", "text": claim, "elliott_cell": r["meaning"],
                "status": status, "score": round(best["score"], 1),
                "copy": cp.meta["id"] if cp else "", "edition": cp.meta["edition"] if cp else "",
                "same_edition": cp.meta["same_edition"] if cp else "",
                "scan_page": page["n"] if page and cp.meta["kind"] == "ia" else "",
                "printed_page": ((page or {}).get("page") or "") if cp and cp.meta["kind"] == "ia" else "",
                "url": cp.url(page) if cp else "", "method": method,
                "ocr_context": best.get("context", "").strip(),
            }
            rec["claim_key"] = claim_key(rec["emblem_id"], sid, claim)
            m = manual.get(rec["claim_key"])
            if m and m["verdict"] in ("yes", "variant", "no"):
                rec["status"] = "rejected" if m["verdict"] == "no" else "verified"
                if m["verdict"] != "no":
                    meta = next((c for c in copies_meta.get(sid, []) if str(c["id"]) == m["copy"]), {})
                    rec.update({"name_as_printed": m["name_as_printed"], "text": m["text_as_printed"] or claim,
                                "copy": m["copy"], "edition": meta.get("edition", ""),
                                "same_edition": meta.get("same_edition", ""), "scan_page": m.get("scan_page", ""),
                                "printed_page": m["printed_page"], "url": m["url"], "score": 100.0,
                                "method": f"manual ({m['verdict']}; {m['checked_by']}, {m['checked_on']})"})
                status = rec["status"]
            report.append(rec)
            if status == "verified":
                verified.append({k: rec[k] for k in (
                    "emblem_id", "headword", "source_id", "name_as_printed", "text", "copy", "edition",
                    "same_edition", "scan_page", "printed_page", "url", "score", "method")})

    out_local = ROOT / "data/derived/verification.csv"
    with open(out_local, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(report[0]))
        w.writeheader()
        w.writerows(report)
    out = ROOT / "kb/data/meanings_verified.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(verified[0]))
        w.writeheader()
        w.writerows(verified)

    by = defaultdict(lambda: defaultdict(int))
    for rec in report:
        by[rec["source_id"]][rec["status"]] += 1
    print(f"{'source':26} {'verified':>8} {'probable':>8} {'not-found':>9} {'no-copy':>8}", file=sys.stderr)
    for sid, c in by.items():
        print(f"{sid:26} {c['verified']:8} {c['probable']:8} {c['not-found']:9} {c['no-copy']:8}", file=sys.stderr)
    tot = defaultdict(int)
    for rec in report:
        tot[rec["status"]] += 1
    print(dict(tot), file=sys.stderr)


if __name__ == "__main__":
    main()
