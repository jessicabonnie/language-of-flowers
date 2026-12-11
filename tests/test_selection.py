"""Selection pipeline and validation, with a scripted LLM and the hashing embedder
(no Ollama). The KB is built from the committed verified meanings."""
import re

import pytest

from app.domain.lexicon import contradicts, flags
from app.domain.schemas import Concepts, Pick, Selection
from app.domain.selection import SelectionError, select_bouquet
from app.domain.validation import validate
from app.kb.db import connect
from app.kb.index import build_index
from app.kb.retrieval import Candidate
from app.providers.embed.hashing import HashingEmbedder
from app.providers.llm.fake import ScriptedLLM
from kb.build import build

LINE = re.compile(r"^(\d+)\. (.+?) - (.+?)(?: \[French\])? \[\d+ sources?\]$", re.M)


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    path = tmp_path_factory.mktemp("kb") / "kb.sqlite"
    build(path, elliott_csv=None).close()
    db = connect(path)
    emb = HashingEmbedder()
    build_index(db, emb)
    return db, emb


def lines(user):
    return [(int(n), h, m) for n, h, m in LINE.findall(user)]


def pick_clean(user, n=3, extra=()):
    """A valid selection: the first n candidates with untroubled meanings and distinct flowers."""
    out, seen = list(extra), set()
    for num, head, meaning in lines(user):
        if not flags(meaning) and head not in seen and len(out) < n + len(extra):
            seen.add(head)
            out.append({"id": num, "meaning": meaning, "role": "focal" if not out else "accent",
                        "why": f"{meaning} suits the message."})
    return {"flowers": out, "note": "A test bouquet."}


CONCEPTS = {"concepts": ["love", "fidelity", "devotion"], "tone": "positive", "avoid": ["jealousy"]}


def test_happy_path_returns_cited_flowers(kb):
    db, emb = kb
    llm = ScriptedLLM({"Concepts": [CONCEPTS], "Selection": [lambda s, u: pick_clean(u)]})
    r = select_bouquet(db, emb, llm, "I love you", k=30)
    assert r.attempts == 1 and not r.first_attempt_errors and len(r.flowers) == 3
    assert all(f.citations and f.citations[0]["url"] for f in r.flowers)
    assert "love" in llm.calls[1][2]  # the concepts were passed on to selection


def test_retry_fixes_invented_and_contradicting_picks(kb):
    db, emb = kb

    def bad(system, user):
        jealous = next((n, h, m) for n, h, m in lines(user) if "jealous" in m.lower())
        return pick_clean(user, extra=[{"id": 999, "meaning": "Eternal love", "role": "focal", "why": "x"},
                                       {"id": jealous[0], "meaning": jealous[2], "role": "accent", "why": "x"}])

    llm = ScriptedLLM({"Concepts": [{**CONCEPTS, "concepts": ["love", "jealousy"], "avoid": []}],
                       "Selection": [bad, lambda s, u: pick_clean(u)]})
    r = select_bouquet(db, emb, llm, "I love you", k=40)
    assert r.attempts == 2 and not r.repaired
    errs = " ".join(r.first_attempt_errors)
    assert "999 is not a number" in errs and "contradicts a positive message" in errs
    assert "problems" in llm.calls[-1][2]  # the errors were fed back


def test_repair_keeps_valid_picks_when_retries_run_out(kb):
    db, emb = kb
    bad = lambda s, u: pick_clean(u, extra=[{"id": 999, "meaning": "x", "role": "accent", "why": "x"}])  # noqa: E731
    llm = ScriptedLLM({"Concepts": [CONCEPTS], "Selection": [bad, bad, bad]})
    r = select_bouquet(db, emb, llm, "I love you", k=30, retries=2)
    assert r.repaired and r.attempts == 3 and len(r.flowers) == 3


def test_unparseable_replies_fail_cleanly(kb):
    db, emb = kb
    llm = ScriptedLLM({"Concepts": [CONCEPTS], "Selection": ["not json", "{}", "[]"]})
    with pytest.raises(SelectionError):
        select_bouquet(db, emb, llm, "I love you", k=30, retries=2)


def cand(n, emblem, text, headword=None):
    return n, Candidate(doc_id=n, emblem_id=emblem, headword=headword or emblem, kind="single", text=text,
                        language="en", n_sources=1, citations=[])


def test_validation_rules(kb):
    db, _ = kb
    numbered = dict([cand(1, "rose-red", "Love"), cand(2, "rose-white", "I am worthy of you"),
                     cand(3, "myrtle", "Love"), cand(4, "rose-red", "Beauty"), cand(5, "ivy", "Fidelity")])
    c = Concepts(concepts=["love", "devotion"], tone="positive", avoid=[])

    def sel(*picks):
        return Selection(flowers=[Pick(id=i, meaning=m, role=r, why="because") for i, m, r in picks], note="n")

    ok = validate(db, sel((1, "Love", "focal"), (2, "I am worthy of you", "accent"), (5, "Fidelity", "greenery")),
                  numbered, c)
    assert not ok.errors
    assert any("Unity" in " ".join(x["meanings"]) for x in ok.combinations)  # red + white roses
    wrong_echo = validate(db, sel((1, "Fidelity", "focal"), (3, "Love", "accent"), (5, "Fidelity", "accent")),
                          numbered, c)
    assert any("not 'Fidelity'" in e for e in wrong_echo.errors)
    twice = validate(db, sel((1, "Love", "focal"), (4, "Beauty", "accent"), (5, "Fidelity", "accent")), numbered, c)
    assert any("chosen twice" in e for e in twice.errors)
    no_focal = validate(db, sel((1, "Love", "accent"), (3, "Love", "accent"), (5, "Fidelity", "accent")), numbered, c)
    assert any("focal" in e for e in no_focal.errors)


def test_lexicon():
    assert contradicts("Jealousy", "positive") == {"hostile"}
    assert contradicts("Grief", "positive") == {"sad"} and not contradicts("Grief", "sympathetic")
    assert not flags("Warmth of heart") and not flags("Painting") and not flags("Thoughts of absent friends")
