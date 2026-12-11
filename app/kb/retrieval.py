"""Hybrid retrieval: given a user's message, return candidate (flower, meaning) pairs from the
knowledge base, each with its citations. The LLM later chooses only among these ids.

Vector search (meaning similarity, multilingual) and FTS5 keyword search are fused with
reciprocal-rank fusion (RRF).
"""
import json
import re
from dataclasses import dataclass, field

import sqlite_vec

RRF_K = 60
STOP = set("""a an and are as at be been but by can do for from had has have he her him his how i i'm im
if in into is it its just me my no not of on or our she so than that the their them then there they
this to too us very was we were what when which who will with would you your yours i've ive don't dont
want wish tell say feel feeling really""".split())


@dataclass
class Candidate:
    doc_id: int
    emblem_id: str
    headword: str
    kind: str
    text: str
    language: str
    n_sources: int
    citations: list[dict] = field(repr=False)
    score: float = 0.0
    vec_rank: int | None = None
    fts_rank: int | None = None


def check_index(db, embedder) -> dict:
    meta = dict(db.execute("SELECT key, value FROM kb_meta").fetchall())
    if meta.get("embed_model") != embedder.model_id:
        raise RuntimeError(f"index was built with {meta.get('embed_model')!r}, querying with {embedder.model_id!r}: "
                           "rebuild with `uv run python -m app.kb.index`")
    return meta


def fts_query(message: str) -> str | None:
    words = [w for w in re.findall(r"[a-zà-ÿ']{3,}", message.lower()) if w not in STOP]
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words)) or None


def split_queries(message: str) -> list[str]:
    """The whole message plus each sentence or clause of it, so that every idea in a
    multi-part message ("I'm sorry. Please forgive me.") gets its own search."""
    parts = [p.strip() for p in re.split(r"[.!?;]+|\s(?:and|but)\s", message) if len(p.strip()) > 2]
    return list(dict.fromkeys([message.strip(), *parts]))


def retrieve(db, embedder, message: str | list[str], k: int = 30, per_method: int = 60,
             max_same_text: int = 4, floor: int = 2) -> list[Candidate]:
    """Top-k candidates for `message`: a string (split into sentences/clauses) or a list of
    queries (e.g. concepts an LLM extracted). Each query is searched by vector and keyword,
    and all the rankings are fused with RRF. `max_same_text` caps how many flowers sharing one
    meaning ("Love") are returned, so the list stays varied. The top `floor` results of every
    query and method always come first, so one broad concept ("love") can't crowd out the others."""
    queries = split_queries(message) if isinstance(message, str) else list(message)
    ranks: dict[int, dict[str, int]] = {}
    for qi, (query, qv) in enumerate(zip(queries, embedder.embed(queries), strict=True)):
        for rank, (rowid, _dist) in enumerate(db.execute(
                "SELECT rowid, distance FROM search_vec WHERE embedding MATCH ? AND k = ? ORDER BY distance",
                (sqlite_vec.serialize_float32(qv), per_method)), start=1):
            ranks.setdefault(rowid, {})[f"vec{qi}"] = rank
        q = fts_query(query)
        if q:
            for rank, (rowid,) in enumerate(db.execute(
                    "SELECT rowid FROM search_fts WHERE search_fts MATCH ? ORDER BY bm25(search_fts, 1.0, 0.2) LIMIT ?",
                    (q, per_method)), start=1):
                ranks.setdefault(rowid, {})[f"fts{qi}"] = rank
    def score(r):
        return sum(1 / (RRF_K + x) for x in r.values()) + (1 if min(r.values()) <= floor else 0)
    scored = sorted(ranks.items(), key=lambda kv: -score(kv[1]))
    out: list[Candidate] = []
    per_text: dict[str, int] = {}
    for rowid, r in scored:
        d = db.execute("SELECT * FROM search_doc WHERE id = ?", (rowid,)).fetchone()
        key = d["text"].lower()
        if per_text.get(key, 0) >= max_same_text:
            continue
        per_text[key] = per_text.get(key, 0) + 1
        out.append(Candidate(doc_id=d["id"], emblem_id=d["emblem_id"], headword=d["headword"], kind=d["kind"],
                             text=d["text"], language=d["language"], n_sources=d["n_sources"],
                             citations=json.loads(d["citations"]),
                             score=round(sum(1 / (RRF_K + x) for x in r.values()), 5),
                             vec_rank=min((v for key, v in r.items() if key.startswith("vec")), default=None),
                             fts_rank=min((v for key, v in r.items() if key.startswith("fts")), default=None)))
        if len(out) >= k:
            break
    return out
