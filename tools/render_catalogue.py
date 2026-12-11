#!/usr/bin/env python3
"""Render research/catalogue.yaml (the source of truth) to research/catalogue.md.

Usage:
    python3 tools/render_catalogue.py [catalogue.yaml] [catalogue.md]
    python3 tools/render_catalogue.py --check      # validate only (ids, relation targets)

Uses PyYAML when installed. Otherwise falls back to a small parser for the strict
YAML subset the catalogue is written in: block maps and lists, two-space indents,
scalars that are JSON literals (double-quoted strings, numbers, true/false/null, [] or {}).
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IN = ROOT / "research" / "catalogue.yaml"
DEFAULT_OUT = ROOT / "research" / "catalogue.md"

TYPE_ORDER = ["precursor", "book", "periodical-article", "ephemera", "plant-lore", "scholarly", "finding-aid"]
TYPE_TITLES = {
    "precursor": "Precursors (selam accounts, early sources)",
    "book": "Books and dictionaries",
    "periodical-article": "Periodicals",
    "ephemera": "Ephemera and visual material",
    "plant-lore": "Related plant-lore traditions",
    "scholarly": "Scholarly studies",
    "finding-aid": "Finding aids, collections and exhibits",
}
REL_LABEL = {
    "translation-of": "Translation of",
    "adaptation-of": "Adaptation of",
    "reissue-of": "Reissue of",
    "plagiarism-of": "Piracy / plagiarism of",
    "cites": "Cites",
    "related-to": "Related to",
}
REL_INVERSE = {
    "translation-of": "Translations",
    "adaptation-of": "Adaptations",
    "reissue-of": "Reissues",
    "plagiarism-of": "Piracies",
    "cites": "Cited by",
    "related-to": "Related",
}


# ------------------------------------------------------------------ loading
def _parse_simple_yaml(text):
    """Parse the strict YAML subset written by the catalogue build."""
    lines = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        lines.append((indent, raw.strip()))
    pos = 0

    def scalar(s):
        return json.loads(s)

    def parse_block(indent):
        nonlocal pos
        if lines[pos][1].startswith("- "):
            return parse_list(indent)
        return parse_map(indent)

    def parse_map(indent, first=None):
        nonlocal pos
        out = {}
        while pos < len(lines) or first is not None:
            if first is not None:
                content, first = first, None
            else:
                ind, content = lines[pos]
                if ind != indent or content.startswith("- "):
                    break
                pos += 1
            key, _, rest = content.partition(":")
            rest = rest.strip()
            if rest:
                out[key] = scalar(rest)
            else:
                out[key] = parse_block(lines[pos][0])
        return out

    def parse_list(indent):
        nonlocal pos
        out = []
        while pos < len(lines):
            ind, content = lines[pos]
            if ind != indent or not content.startswith("- "):
                break
            pos += 1
            item = content[2:]
            if re.match(r'^[A-Za-z_][\w-]*:( |$)', item):
                out.append(parse_map(indent + 2, first=item))
            else:
                out.append(scalar(item))
        return out

    return parse_block(lines[0][0])


def load(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except ImportError:
        return _parse_simple_yaml(text)


# ------------------------------------------------------------------ checks
def check(works):
    problems = []
    ids = collections.Counter(w["id"] for w in works)
    problems += ["duplicate id: %s" % i for i, n in ids.items() if n > 1]
    for w in works:
        for rel in w.get("relations") or []:
            if rel["target"] not in ids:
                problems.append("%s: relation target %s does not exist" % (w["id"], rel["target"]))
        if w["type"] not in TYPE_ORDER:
            problems.append("%s: unknown type %s" % (w["id"], w["type"]))
    return problems


# ------------------------------------------------------------------ helpers
def sort_year(s):
    m = re.search(r"\d{4}", str(s or ""))
    return int(m.group(0)) if m else 9999


def esc(s):
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")


def authors_str(w, short=False):
    names = []
    for a in w.get("authors") or []:
        if short and a["role"] in ("publisher", "illustrator", "engraver", "introduction", "translator", "painter", "composer") \
                and len(w["authors"]) > 1:
            continue
        names.append(a["name"] if a["role"] == "author" else "%s (%s)" % (a["name"], a["role"]))
    return "; ".join(names)


def ncopies(w):
    return sum(len(e.get("copies") or []) for e in w.get("editions") or [])


def is_not_found(w):
    return ncopies(w) == 0 and "not-found-online" in (w.get("notes") or "") + " ".join(
        (e.get("note") or "") for e in w.get("editions") or [])


def anchor(wid):
    return wid


def verified_mark(v):
    return {True: "verified", False: "unverified", "unknown": "unchecked"}.get(v, str(v))


# ------------------------------------------------------------------ rendering
def render(works):
    by_id = {w["id"]: w for w in works}
    inverse = collections.defaultdict(list)
    for w in works:
        for rel in w.get("relations") or []:
            inverse[rel["target"]].append((rel["type"], w["id"], rel.get("note")))

    out = []
    p = out.append
    p("# Catalogue of older language-of-flowers resources available online")
    p("")
    p("Generated by `tools/render_catalogue.py` from `research/catalogue.yaml`. Do not edit this file by hand: "
      "edit the YAML and re-run the script.")
    p("")
    p("The catalogue merges four research reports: `american-books.md`, `british-books.md`, "
      "`origins-and-continental.md` and `ephemera-periodicals-and-bibliographies.md`. "
      "Each work is listed once. True duplicates found by more than one report are combined; their copies are "
      "merged and every source file is listed. Translations, adaptations and piracies are separate entries, "
      "linked to their original. Works known from leads or bibliographies but not found online are kept, with "
      "no copies and the note `not-found-online`.")
    p("")
    p("**Verification.** Each copy keeps the status its report gave it: *verified* (the report checked the link "
      "or an official API), *unverified* (reported as not fetched, search-only or blocked, e.g. HathiTrust records "
      "taken from the Online Books Page, BHL, Gallica links taken from Europeana), or *unchecked* (the report "
      "does not say). Internet Archive items normally offer page scans, PDF and uncorrected OCR text.")
    p("")

    # summary counts
    p("## Summary")
    p("")
    ed_total = sum(len(w.get("editions") or []) for w in works)
    cp_total = sum(ncopies(w) for w in works)
    cp_ver = sum(1 for w in works for e in w.get("editions") or [] for c in e.get("copies") or [] if c.get("verified") is True)
    p("- Works: **%d**; editions: **%d**; online copies: **%d** (%d verified)." % (len(works), ed_total, cp_total, cp_ver))
    p("- Works with no copy online (`not-found-online`): **%d**." % sum(1 for w in works if is_not_found(w)))
    rels = collections.Counter(r["type"] for w in works for r in w.get("relations") or [])
    p("- Relations: " + ", ".join("%s %d" % (k, v) for k, v in sorted(rels.items())) + ".")
    p("")
    p("| Type | Works |")
    p("|---|---|")
    tc = collections.Counter(w["type"] for w in works)
    for t in TYPE_ORDER:
        p("| %s | %d |" % (t, tc.get(t, 0)))
    p("")
    p("| Language | Works |")
    p("|---|---|")
    for lang, n in collections.Counter(w["language"] for w in works).most_common():
        p("| %s | %d |" % (esc(lang), n))
    p("")
    p("| has_dictionary | Works |")
    p("|---|---|")
    for k in ("yes", "partial", "likely", "no", "unknown"):
        p("| %s | %d |" % (k, sum(1 for w in works if w["has_dictionary"] == k)))
    p("")

    # index table
    p("## Index")
    p("")
    p("All works, sorted by first-publication year. Undated works come last.")
    p("")
    p("| Year | Title | Author | Language | Type | Editions | Dictionary |")
    p("|---|---|---|---|---|---|---|")
    for w in sorted(works, key=lambda w: (sort_year(w["first_published"]), w["title"].lower())):
        neds = sum(1 for e in w.get("editions") or [] if e.get("copies"))
        p("| %s | [%s](#%s) | %s | %s | %s | %d | %s |" % (
            esc(w["first_published"]), esc(w["title"]), anchor(w["id"]), esc(authors_str(w, short=True)),
            esc(w["language"]), w["type"], neds, w["has_dictionary"]))
    p("")
    p("*Editions* counts editions with at least one online copy.")
    p("")

    # full entries
    for t in TYPE_ORDER:
        group = sorted((w for w in works if w["type"] == t),
                       key=lambda w: (sort_year(w["first_published"]), w["title"].lower()))
        if not group:
            continue
        p("## %s" % TYPE_TITLES[t])
        p("")
        for w in group:
            p('<a id="%s"></a>' % anchor(w["id"]))
            p("### %s (%s)" % (w["title"], w["first_published"]))
            p("")
            if w.get("title_english"):
                p("*%s*" % w["title_english"])
                p("")
            meta = []
            if w.get("authors"):
                meta.append("**Authors:** " + authors_str(w))
            meta.append("**Language:** %s; **Country:** %s" % (w["language"], w["country"]))
            meta.append("**Dictionary:** %s; **id:** `%s`" % (w["has_dictionary"], w["id"]))
            for m in meta:
                p("- " + m)
            for rel in w.get("relations") or []:
                tgt = by_id.get(rel["target"])
                ttl = tgt["title"] if tgt else rel["target"]
                p("- **%s** [%s](#%s)%s" % (REL_LABEL.get(rel["type"], rel["type"]), ttl, anchor(rel["target"]),
                                            (": " + rel["note"]) if rel.get("note") else ""))
            for rtype in REL_INVERSE:
                items = [(src, note) for (rt, src, note) in inverse.get(w["id"], []) if rt == rtype]
                if items:
                    p("- **%s:** " % REL_INVERSE[rtype] + "; ".join(
                        "[%s](#%s) (%s, %s)" % (by_id[s]["title"], anchor(s), by_id[s]["language"], by_id[s]["first_published"])
                        for s, _ in items))
            if w.get("notes"):
                p("- **Notes:** " + w["notes"])
            p("- **Sources:** " + ", ".join("`%s`" % s for s in w.get("sources") or []))
            p("")
            eds = w.get("editions") or []
            if eds:
                p("Editions:")
                p("")
                for e in eds:
                    head = ", ".join(x for x in (e.get("year"), e.get("place"), e.get("publisher")) if x)
                    p("- **%s**%s" % (head or "edition", (". " + e["note"]) if e.get("note") else ""))
                    for c in e.get("copies") or []:
                        bits = [c["repository"]]
                        if c.get("holding_library"):
                            bits.append(c["holding_library"])
                        bits.append(c["format"])
                        bits.append(verified_mark(c.get("verified")))
                        extra = (" (" + c["check_note"] + ")") if c.get("check_note") else ""
                        p("  - <%s> - %s%s" % (c["url"], ", ".join(bits), extra))
                p("")
            if w.get("links"):
                p("Related links:")
                p("")
                for l in w["links"]:
                    v = (" - " + verified_mark(l["verified"])) if "verified" in l else ""
                    p("- <%s>%s%s" % (l["url"], (" - " + l["note"]) if l.get("note") else "", v))
                p("")
    return "\n".join(out) + "\n"


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    src = Path(args[0]) if args else DEFAULT_IN
    dst = Path(args[1]) if len(args) > 1 else DEFAULT_OUT
    works = load(src)
    problems = check(works)
    for pr in problems:
        print("PROBLEM:", pr, file=sys.stderr)
    if "--check" in argv:
        print("%d works; %d problems" % (len(works), len(problems)))
        return 1 if problems else 0
    if problems:
        return 1
    dst.write_text(render(works), encoding="utf-8")
    print("wrote %s (%d works)" % (dst, len(works)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
