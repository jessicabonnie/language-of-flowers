#!/usr/bin/env python3
"""Extract Table 2 of Brent Elliott (2013), "The Victorian Language of Flowers"
(RHS Occasional Papers from the RHS Lindley Library, vol. 10) into long-format CSV.

Table 2 compares the meanings given to each plant by 13 historical sources.
Rows are separated by horizontal rules; columns are located per page from the
header row (odd and even pages are offset). Footnote numbers after a plant name
point to Elliott's Latin identification at the foot of the page.

The paper is in copyright, so the PDF and this script's output stay in data/
(gitignored). Only the script is committed; rerun it from a local copy of the PDF.

Usage:
  uv run --group data python tools/extract_elliott_table2.py \
      data/sources/elliott-2013-victorian-language-of-flowers.pdf data/derived/elliott_table2.csv
"""
import csv
import re
import sys
from pathlib import Path

import pdfplumber

SOURCES = ["Delachénaye", "La Tour", "Phillips", "Bourne", "Hooper", "Miller", "Tyas 1",
           "Catholic", "Tyas 2", "Ingram", "Anon 1", "Greenaway", "Anon 2"]
HEADER_TOKENS = ["Plant", "Delachénaye", "La", "Phillips", "Bourne", "Hooper", "Miller", "Tyas",
                 "Catholic", "Tyas", "Ingram", "Anon", "Greenaway", "Anon2"]


def column_starts(words):
    """x0 of each of the 14 header cells (Plant + 13 sources), read off the header row."""
    plant = next(w for w in words if w["text"] == "Plant")
    row = sorted((w for w in words if abs(w["top"] - plant["top"]) < 2), key=lambda w: w["x0"])
    starts, i = [], 0
    for w in row:
        if i < len(HEADER_TOKENS) and w["text"] == HEADER_TOKENS[i]:
            starts.append(w["x0"])
            i += 1
    if len(starts) != 14:
        raise ValueError(f"header parse failed: {[w['text'] for w in row]}")
    return starts, plant["bottom"]


def join_lines(words):
    """Join words of one cell in reading order, undoing end-of-line hyphenation."""
    lines = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(lines[-1][0] - w["top"]) < 2:
            lines[-1][1].append(w["text"])
        else:
            lines.append([w["top"], [w["text"]]])
    text = ""
    for _, toks in lines:
        line = " ".join(toks)
        if text.endswith("-") and line[:1].islower():
            text = text[:-1] + line
        else:
            text = f"{text} {line}" if text else line
    return text.strip()


def footnotes(text):
    """Parse '1 Robinia pseudacacia 2 Robinia hispida ...' at the foot of the page."""
    notes, expected = {}, 1
    # Markers are "7 " or grouped "3, 4 "; they can follow "spp." or "cvs" with no space
    # ("spp.16", "cvs19"), and are followed by a capitalised name, which keeps numbers in
    # prose ("lists 16 different plants") from being read as markers.
    parts = re.split(r'(?:^|(?<=[\s.a-z]))(\d{1,2}(?:,\s*\d{1,2})*)\s(?=[A-Z“"‘(?])', text)
    # parts: ['', '1', 'Spilanthus = ...', '2', 'Robinia ...', ...]
    last = []
    for k in range(1, len(parts) - 1, 2):
        nums = [int(n) for n in re.findall(r"\d+", parts[k])]
        if nums[0] == expected:
            for n in nums:
                notes[n] = parts[k + 1].strip()
            expected = nums[-1] + 1
            last = nums
        elif last:  # a number that belongs inside the previous note
            for n in last:
                notes[n] += f" {parts[k]} {parts[k + 1].strip()}"
    return notes


def extract(pdf_path):
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for pno, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if "Table 2. Comparison" not in text:
                continue
            # Running heads in the margins are set sideways: drop non-upright characters.
            page = page.filter(lambda o: o.get("object_type") != "char" or o.get("upright", True))
            words = page.extract_words()
            starts, header_bottom = column_starts(words)
            rules = sorted({round(l["top"], 1) for l in page.lines
                            if abs(l["top"] - l["bottom"]) < 0.5 and l["top"] > header_bottom - 1})
            table_bottom = rules[-1]
            notes = footnotes(join_lines([w for w in words if w["top"] > table_bottom + 1]))
            bands = list(zip(rules[:-1], rules[1:]))
            right_edge = starts[-1] + (starts[-1] - starts[-2]) + 2
            # Split characters into columns *before* forming words, so text in
            # adjacent cells that touches is not merged into one word.
            edges = [x - 3 for x in starts] + [right_edge]
            col_words = []
            for i in range(len(starts)):
                lo, hi = edges[i], edges[i + 1]
                sub = page.filter(lambda o, lo=lo, hi=hi: o.get("object_type") != "char"
                                  or lo <= (o["x0"] + o["x1"]) / 2 < hi)
                col_words.append(sub.extract_words())
            # On the last page the footnotes sit inside the final ruled band.
            for top, bottom in list(bands):
                band_text = join_lines([w for w in words if top < (w["top"] + w["bottom"]) / 2 < bottom])
                if re.match(r"1 [A-Z]", band_text):
                    notes.update(footnotes(band_text))
                    bands.remove((top, bottom))
            for top, bottom in bands:
                cells = [[w for w in col_words[i] if top < (w["top"] + w["bottom"]) / 2 < bottom]
                         for i in range(len(starts))]
                plant_words = sorted(cells[0], key=lambda w: (round(w["top"]), w["x0"]))
                # Footnote marker: a bare number sitting to the right of the plant name.
                fn = [w for w in plant_words if w["text"].isdigit() and w["x0"] > starts[1] - 10]
                name_words = [w for w in plant_words if w not in fn]
                headword = join_lines(name_words)
                if not headword:
                    continue
                fn_no = int(fn[0]["text"]) if fn else None
                latin = notes.get(fn_no, "") if fn_no else ""
                for i, src in enumerate(SOURCES, start=1):
                    meaning = join_lines(cells[i])
                    if meaning:
                        rows.append({"pdf_page": pno, "headword": headword, "footnote": fn_no or "",
                                     "elliott_identification": latin, "source": src,
                                     "meaning": meaning})
    return rows


def cross_references(pdf_path):
    """Elliott's list of alternative names after the table: 'Achillea, see Milfoil; ...'."""
    refs = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if "Achillea, see Milfoil" in text:
                body = text[text.index("Achillea, see Milfoil"):]
                body = re.sub(r"\s*\n\s*", " ", body)
                for name, target in re.findall(r"([^;]+?), see ([^;]+)", body):
                    refs.append({"name": name.strip(), "see": target.strip().rstrip(".")})
    return refs


def main(pdf_path, out_path):
    refs = cross_references(pdf_path)
    if refs:
        ref_path = Path(out_path).with_name("elliott_crossrefs.csv")
        with open(ref_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["name", "see"])
            w.writeheader()
            w.writerows(refs)
        print(f"{len(refs)} cross-references -> {ref_path}", file=sys.stderr)
    rows = extract(pdf_path)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    heads = {(r["pdf_page"], r["headword"]) for r in rows}
    print(f"{len(rows)} meanings for {len(heads)} headwords -> {out_path}", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:3])
