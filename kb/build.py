#!/usr/bin/env python3
"""Build the meanings knowledge base (SQLite) from kb/seed/*.yaml and local extractions.

    uv run python kb/build.py                    # -> data/kb.sqlite
    uv run python kb/build.py --db /tmp/kb.sqlite --elliott path/to/elliott_table2.csv

Meanings come from two places:
  kb/data/meanings_verified.csv  committed: claims verified against the original
                                 public-domain sources (tools/verify_meanings.py)
  data/derived/                  local only (in copyright): Elliott (2013) Table 2, used
                                 for his Latin identifications and for the claims not yet
                                 verified, which are loaded with verified_original = 0
"""
import argparse
import csv
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
KB = ROOT / "kb"

COLOURS = {"red", "white", "yellow", "pink", "blue", "purple", "scarlet", "crimson", "orange",
           "variegated", "striped", "dark", "deep red", "rose", "black", "green", "lilac"}
STATES = {"dried", "withered", "dead", "broken", "double", "single", "full-blown", "wild",
          "pencilled", "panachée"}
PARTS = {"bud": "bud", "buds": "bud", "rosebud": "bud", "rosebuds": "bud", "leaf": "leaf",
         "leaves": "leaf", "branch": "branch", "sprig": "sprig", "wreath": "wreath",
         "garland": "garland", "crown": "crown", "tendrils": "tendril", "bouquet": "bouquet",
         "seed": "seed", "fruit": "fruit", "berries": "fruit"}


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"\[.*?\]", "", text.lower()).replace("&", " ")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def parse_headword(headword):
    """Very rough split of 'Rose, white, dried' into colour / part / state (parse='auto')."""
    words = [w.strip().lower() for w in re.split(r"[,\s]+", re.sub(r"\[.*?\]", "", headword)) if w]
    colour = next((w for w in words if w in COLOURS), None)
    state = next((w for w in words if w in STATES), None)
    part = next((PARTS[w] for w in words if w in PARTS), None)
    return colour, part, state


def split_qualifiers(meaning):
    """'Elegance [mistake for Rose acacia]' -> ('Elegance', 'mistake for Rose acacia')."""
    quals = re.findall(r"\[([^\]]*)\]?", meaning)
    text = re.sub(r"\[[^\]]*\]?", "", meaning).strip(" ;,")
    return re.sub(r"\s+", " ", text), "; ".join(q.strip() for q in quals) or None


def confidence(identification):
    if not identification:
        return "unknown"
    if "?" in identification or " or " in identification:
        return "uncertain"
    return "probable"


class Builder:
    def __init__(self, db):
        self.db = db
        self.sources = {}

    def ensure_emblem(self, eid, headword, kind="single", notes=None):
        if not self.db.execute("SELECT 1 FROM emblem WHERE id=?", (eid,)).fetchone():
            colour, part, state = parse_headword(headword) if kind == "single" else (None,) * 3
            self.db.execute(
                "INSERT INTO emblem(id, kind, headword, colour, part, state, notes) VALUES (?,?,?,?,?,?,?)",
                (eid, kind, headword, colour, part, state, notes))
            self.db.execute("INSERT OR IGNORE INTO emblem_name(emblem_id, name, kind) VALUES (?,?,?)",
                            (eid, headword, "headword"))
        elif kind != "single":
            self.db.execute("UPDATE emblem SET kind=? WHERE id=?", (kind, eid))

    def load_sources(self):
        for s in yaml.safe_load((KB / "seed/sources.yaml").read_text()):
            self.db.execute(
                "INSERT INTO source(id, short_name, author, title, year, place, publisher, language,"
                " catalogue_id, notes) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (s["id"], s["short_name"], s.get("author"), s["title"], s.get("year"), s.get("place"),
                 s.get("publisher"), s["language"], s.get("catalogue_id"), s.get("notes")))
            self.sources[s["short_name"]] = (s["id"], s["language"])

    def language_of(self, source_id):
        return self.db.execute("SELECT language FROM source WHERE id=?", (source_id,)).fetchone()[0]

    def add_claim(self, r, verified):
        self.ensure_emblem(r["emblem_id"], r["headword"])
        if r.get("name_as_printed"):
            self.db.execute("INSERT OR IGNORE INTO emblem_name(emblem_id, name, kind, source_id)"
                            " VALUES (?,?,?,?)", (r["emblem_id"], r["name_as_printed"], "as-printed", r["source_id"]))
        page = r.get("printed_page") or (f"scan n{r['scan_page']}" if r.get("scan_page") else "")
        self.db.execute(
            "INSERT INTO meaning(emblem_id, source_id, text, language, via, locator, url, verified_original, notes)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (r["emblem_id"], r["source_id"], r["text"], self.language_of(r["source_id"]),
             "original" if verified else "elliott-2013-table2",
             f"{r['copy']}, p. {page}" if verified and page else (r["copy"] if verified else None),
             r["url"] if verified else None, int(verified),
             f"{r['edition']}; match {r['score']} ({r['method']})" if verified
             else f"unverified ({r['status']}); Elliott 2013 Table 2"))

    def load_verified(self, path):
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        for r in rows:
            self.add_claim(r, verified=True)
        return len(rows)

    def load_elliott_local(self, table_csv, verification_csv):
        """Local only: Elliott's identifications, and claims not yet verified."""
        n = 0
        if Path(table_csv).exists():
            for r in csv.DictReader(open(table_csv, encoding="utf-8")):
                ident = r["elliott_identification"].strip()
                if not ident:
                    continue
                plant_id = slug(ident)
                self.db.execute(
                    "INSERT OR IGNORE INTO plant(id, scientific_name, identification_by, confidence)"
                    " VALUES (?,?,?,?)", (plant_id, ident, "elliott-2013", confidence(ident)))
                self.ensure_emblem(slug(r["headword"]), r["headword"])
                self.db.execute("UPDATE emblem SET plant_id=? WHERE id=? AND plant_id IS NULL",
                                (plant_id, slug(r["headword"])))
        if Path(verification_csv).exists():
            for r in csv.DictReader(open(verification_csv, encoding="utf-8")):
                if r["status"] not in ("verified", "rejected"):
                    self.add_claim(r, verified=False)
                    n += 1
        return n

    def load_combinations(self):
        for c in yaml.safe_load((KB / "seed/combinations.yaml").read_text()):
            self.ensure_emblem(c["emblem"], c["headword"], kind=c["kind"], notes=c.get("notes"))
            self.db.execute("INSERT INTO combination_rule(combination_id, mode, notes) VALUES (?,?,?)",
                            (c["emblem"], c.get("mode", "replaces"), c.get("notes")))
            for m in c["members"]:
                self.ensure_emblem(m["id"], m["id"].replace("-", " ").capitalize(),
                                   notes="created as a combination member; no meanings of its own yet")
                self.db.execute(
                    "INSERT INTO combination_member(combination_id, member_id, role, min_count)"
                    " VALUES (?,?,?,?)", (c["emblem"], m["id"], m.get("role", "member"), m.get("min_count", 1)))
            for mm in c.get("meanings", []):
                lang = self.db.execute("SELECT language FROM source WHERE id=?", (mm["source"],)).fetchone()[0]
                self.db.execute(
                    "INSERT INTO meaning(emblem_id, source_id, text, text_english, language, via)"
                    " VALUES (?,?,?,?,?,?)",
                    (c["emblem"], mm["source"], mm["text"], mm.get("text_english"), lang, mm["via"]))

    def load_grammar(self):
        for g in yaml.safe_load((KB / "seed/grammar_rules.yaml").read_text()):
            if g.get("applies_to"):
                self.ensure_emblem(g["applies_to"], g["applies_to"].replace("-", " ").capitalize(),
                                   notes="created by a grammar rule")
            self.db.execute(
                "INSERT INTO grammar_rule(id, source_id, scope, kind, applies_to, condition, effect,"
                " effect_value, renderable, quote, via, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (g["id"], g["source"], g["scope"], g["kind"], g.get("applies_to"),
                 json.dumps(g["condition"]), g["effect"],
                 json.dumps(g["effect_value"]) if "effect_value" in g else None,
                 int(g.get("renderable", True)), g["quote"], g.get("via"), g.get("notes")))


def build(db_path, elliott_csv=None, verified_csv=KB / "data/meanings_verified.csv",
          verification_csv=None):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript((KB / "schema.sql").read_text())
    b = Builder(db)
    b.load_sources()
    v = b.load_verified(verified_csv) if verified_csv and Path(verified_csv).exists() else 0
    n = b.load_elliott_local(elliott_csv, verification_csv) if elliott_csv else 0
    b.load_combinations()
    b.load_grammar()
    db.commit()
    counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("source", "plant", "emblem", "meaning", "combination_member", "grammar_rule")}
    print(f"{db_path}: {counts} (verified: {v}, unverified local: {n})", file=sys.stderr)
    return db


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=ROOT / "data/kb.sqlite")
    ap.add_argument("--elliott", default=ROOT / "data/derived/elliott_table2.csv")
    ap.add_argument("--verification", default=ROOT / "data/derived/verification.csv")
    ap.add_argument("--verified-only", action="store_true", help="ignore local Elliott data")
    a = ap.parse_args()
    if a.verified_only:
        build(a.db)
    else:
        build(a.db, a.elliott, verification_csv=a.verification)
