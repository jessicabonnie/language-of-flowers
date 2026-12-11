#!/usr/bin/env python3
"""Evaluate candidate retrieval on the golden set (app/eval/messages.yaml).

For each message it reports how many of the top-N candidates have an appropriate meaning
(hits@N), for keyword-only, vector-only and hybrid retrieval, and prints the hybrid top list.

    uv run python scripts/eval_retrieval.py              # needs `uv run python -m app.kb.index` first
    uv run python scripts/eval_retrieval.py --show 10 --min-hits 3
"""
import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings  # noqa: E402
from app.kb.db import connect  # noqa: E402
from app.kb.retrieval import check_index, retrieve  # noqa: E402
from app.providers.embed import make_embedder  # noqa: E402

GOLDEN = Path(__file__).resolve().parent.parent / "app/eval/messages.yaml"


class _NoVec:
    """Embedder stand-in that makes vector search return nothing useful (keyword-only mode)."""
    def __init__(self, dim, model_id):
        self.dim, self.model_id = dim, model_id

    def embed(self, texts):
        return [[0.0] * self.dim for _ in texts]


def hits(cands, expect, n):
    return sum(any(e in c.text.lower() for e in expect) for c in cands[:n])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=10, help="score the top N candidates")
    ap.add_argument("--show", type=int, default=6, help="print the top N hybrid candidates per message")
    ap.add_argument("--min-hits", type=int, default=3, help="a message passes with at least this many hits@N")
    ap.add_argument("--floor", type=int, default=2, help="retrieve(): top results per query always kept")
    a = ap.parse_args()
    s = get_settings()
    db = connect(s.kb_db)
    emb = make_embedder(s)
    meta = check_index(db, emb)
    print(f"index: {meta['n_docs']} docs, {meta['n_meanings']} verified meanings, {meta['embed_model']}\n")
    novec = _NoVec(int(meta["embed_dim"]), emb.model_id)
    totals, failed = {"keyword": 0, "vector": 0, "hybrid": 0}, []
    for item in yaml.safe_load(GOLDEN.read_text()):
        msg, expect = item["message"], [e.lower() for e in item["expect"]]
        hybrid = retrieve(db, emb, msg, k=max(a.n, a.show), floor=a.floor)
        vec_only = sorted((c for c in retrieve(db, emb, msg, k=200) if c.vec_rank), key=lambda c: c.vec_rank)
        kw_only = [c for c in retrieve(db, novec, msg, k=200) if c.fts_rank]
        kw_only.sort(key=lambda c: c.fts_rank)
        h = {"keyword": hits(kw_only, expect, a.n), "vector": hits(vec_only, expect, a.n), "hybrid": hits(hybrid, expect, a.n)}
        for key in totals:
            totals[key] += h[key]
        ok = h["hybrid"] >= a.min_hits
        if not ok:
            failed.append(msg)
        print(f"{'PASS' if ok else 'FAIL'}  {msg}   hits@{a.n}: keyword {h['keyword']}  vector {h['vector']}  hybrid {h['hybrid']}")
        for c in hybrid[:a.show]:
            mark = "*" if any(e in c.text.lower() for e in expect) else " "
            print(f"   {mark} {c.headword:28.28} {c.text[:48]:48} [{c.n_sources} src, {c.language}]")
    n = len(yaml.safe_load(GOLDEN.read_text()))
    print(f"\nmean hits@{a.n}: " + "  ".join(f"{k} {v / n:.1f}" for k, v in totals.items()))
    print(f"{n - len(failed)}/{n} messages pass (hybrid hits@{a.n} >= {a.min_hits})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
