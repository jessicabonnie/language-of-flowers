"""Search index and retrieval, on a KB built from the committed verified meanings.
Uses the hashing embedder, so no Ollama or model download is needed."""
import pytest

from app.kb.db import connect
from app.kb.index import build_index, norm_meaning
from app.kb.retrieval import check_index, fts_query, retrieve, split_queries
from app.providers.embed.cache import CachedEmbedder
from app.providers.embed.hashing import HashingEmbedder
from kb.build import build


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    path = tmp_path_factory.mktemp("kb") / "kb.sqlite"
    build(path, elliott_csv=None).close()  # committed kb/data/meanings_verified.csv only
    db = connect(path)
    # one unverified meaning: must never reach the index
    db.execute("INSERT INTO meaning(emblem_id, source_id, text, language, via, verified_original)"
               " VALUES ('rose', 'greenaway-1884', 'Zzyzx unverified', 'en', 'test', 0)")
    emb = HashingEmbedder()
    meta = build_index(db, emb)
    return db, emb, meta


def test_index_groups_sources_and_keeps_only_verified(kb):
    db, _, meta = kb
    assert int(meta["n_meanings"]) == db.execute("SELECT count(*) FROM meaning WHERE verified_original=1").fetchone()[0]
    assert int(meta["n_docs"]) < int(meta["n_meanings"])  # same meaning from several sources -> one doc
    assert not db.execute("SELECT 1 FROM search_doc WHERE text LIKE 'Zzyzx%'").fetchone()
    many = db.execute("SELECT n_sources, citations FROM search_doc ORDER BY n_sources DESC LIMIT 1").fetchone()
    assert many["n_sources"] >= 5


def test_retrieve_finds_jealousy(kb):
    db, emb, _ = kb
    cands = retrieve(db, emb, "I am jealous", k=10)
    assert any("jealous" in c.text.lower() for c in cands[:5])
    top = next(c for c in cands if "jealous" in c.text.lower())
    assert top.citations and all(c["url"] for c in top.citations)  # every citation links to a scan


def test_retrieve_accepts_concept_list_and_caps_duplicates(kb):
    db, emb, _ = kb
    cands = retrieve(db, emb, ["love", "fidelity"], k=30, max_same_text=2)
    texts = [c.text.lower() for c in cands]
    assert "love" in texts and any("fidelity" in t for t in texts)
    assert max(texts.count(t) for t in set(texts)) <= 2


def test_check_index_rejects_other_embedder(kb):
    db, _, _ = kb
    with pytest.raises(RuntimeError, match="rebuild"):
        check_index(db, HashingEmbedder(dim=128))


def test_query_helpers():
    assert split_queries("I'm sorry. Please forgive me!") == ["I'm sorry. Please forgive me!", "I'm sorry", "Please forgive me"]
    assert fts_query("I am so very jealous") == '"jealous"'
    assert fts_query("I am") is None
    assert norm_meaning("Love.") == norm_meaning("love")


def test_embed_cache(tmp_path):
    class Counting(HashingEmbedder):
        calls = 0

        def embed(self, texts):
            Counting.calls += len(texts)
            return super().embed(texts)

    c = CachedEmbedder(Counting(), tmp_path / "cache.sqlite")
    first = c.embed(["love", "grief", "love"])
    again = c.embed(["grief", "love"])
    assert Counting.calls == 2 and first[0] == again[1]
