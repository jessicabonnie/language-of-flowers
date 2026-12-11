"""Build the search index the app retrieves candidates from, inside the KB file.

One search document per (emblem, meaning): the same meaning printed by several sources becomes
one document carrying all their citations ("attested in N sources"). Only meanings verified
against the original books are indexed, so every citation the app shows is real.

Tables added: search_doc, search_fts (FTS5, keyword), search_vec (sqlite-vec, cosine), kb_meta.
Re-run after every kb/build.py (embeddings are cached, so it is quick).

    uv run python -m app.kb.index            # uses LOF_KB_DB / LOF_EMBED_MODEL (default bge-m3)
"""
import argparse
import hashlib
import json
import re
import sys
import time
from datetime import UTC, datetime

import sqlite_vec

from app.config import get_settings
from app.kb.db import connect
from app.providers.embed import make_embedder

INDEX_VERSION = "1"


def norm_meaning(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[.;:,!]+$", "", text.strip())).lower()


def build_index(db, embedder, verified_only: bool = True) -> dict:
    rows = db.execute(f"""
        SELECT m.id, m.emblem_id, e.headword, e.kind, m.text, m.text_english, m.language, m.source_id,
               m.url, m.locator, s.short_name, s.author, s.title, s.year
        FROM meaning m JOIN emblem e ON e.id = m.emblem_id JOIN source s ON s.id = m.source_id
        {"WHERE m.verified_original = 1" if verified_only else ""}
        ORDER BY m.emblem_id, m.id""").fetchall()
    docs: dict[tuple, dict] = {}
    for r in rows:
        key = (r["emblem_id"], norm_meaning(r["text"]))
        d = docs.setdefault(key, {"emblem_id": r["emblem_id"], "headword": r["headword"], "kind": r["kind"],
                                  "text": r["text"].strip().rstrip("."), "text_english": r["text_english"],
                                  "language": r["language"], "citations": []})
        d["citations"].append({"meaning_id": r["id"], "source_id": r["source_id"], "short_name": r["short_name"],
                               "author": r["author"], "title": r["title"], "year": r["year"],
                               "text": r["text"], "url": r["url"], "locator": r["locator"]})
    docs_l = list(docs.values())

    texts = [d["text_english"] or d["text"] for d in docs_l]
    unique = list(dict.fromkeys(texts))
    t0 = time.time()
    vec_of = dict(zip(unique, embedder.embed(unique), strict=True))
    dim = len(next(iter(vec_of.values())))

    db.executescript("""
        DROP TABLE IF EXISTS search_doc; DROP TABLE IF EXISTS search_fts; DROP TABLE IF EXISTS search_vec;
        CREATE TABLE IF NOT EXISTS kb_meta (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE search_doc (
            id INTEGER PRIMARY KEY, emblem_id TEXT NOT NULL, headword TEXT NOT NULL, kind TEXT NOT NULL,
            text TEXT NOT NULL, text_english TEXT, language TEXT NOT NULL,
            n_sources INTEGER NOT NULL, citations TEXT NOT NULL);
        CREATE VIRTUAL TABLE search_fts USING fts5(text, headword, tokenize = 'porter unicode61 remove_diacritics 2');
    """)
    db.execute(f"CREATE VIRTUAL TABLE search_vec USING vec0(embedding float[{dim}] distance_metric=cosine)")
    for i, (d, text) in enumerate(zip(docs_l, texts, strict=True), start=1):
        n_sources = len({c["source_id"] for c in d["citations"]})
        db.execute("INSERT INTO search_doc VALUES (?,?,?,?,?,?,?,?,?)",
                   (i, d["emblem_id"], d["headword"], d["kind"], d["text"], d["text_english"], d["language"],
                    n_sources, json.dumps(d["citations"], ensure_ascii=False)))
        db.execute("INSERT INTO search_fts(rowid, text, headword) VALUES (?,?,?)", (i, text, d["headword"]))
        db.execute("INSERT INTO search_vec(rowid, embedding) VALUES (?,?)", (i, sqlite_vec.serialize_float32(vec_of[text])))
    fingerprint = hashlib.sha256(json.dumps([(d["emblem_id"], d["text"], len(d["citations"])) for d in docs_l])
                                 .encode()).hexdigest()[:16]
    meta = {"index_version": INDEX_VERSION, "embed_model": embedder.model_id, "embed_dim": str(dim),
            "n_docs": str(len(docs_l)), "n_meanings": str(len(rows)), "verified_only": str(int(verified_only)),
            "kb_fingerprint": fingerprint, "built_at": datetime.now(UTC).isoformat(timespec="seconds")}
    db.executemany("INSERT OR REPLACE INTO kb_meta VALUES (?,?)", meta.items())
    db.commit()
    meta["embed_seconds"] = round(time.time() - t0, 1)
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="KB file (default: LOF_KB_DB or data/kb.sqlite)")
    ap.add_argument("--include-unverified", action="store_true", help="local experiments only: never ship this")
    a = ap.parse_args()
    s = get_settings()
    db = connect(a.db or s.kb_db)
    meta = build_index(db, make_embedder(s), verified_only=not a.include_unverified)
    print(json.dumps(meta, indent=1), file=sys.stderr)


if __name__ == "__main__":
    main()
