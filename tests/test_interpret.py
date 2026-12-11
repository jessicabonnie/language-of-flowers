"""Tests for bouquet reading. Uses only committed seeds plus a few hand-entered meanings,
so they run without the (gitignored) Elliott extraction."""
import pytest

from kb.build import build
from kb.interpret import Bouquet, Particle, Stem, read_bouquet

ALL_ENGLISH = ["phillips-1825", "tyas-1853", "ingram-1869", "greenaway-1884",
               "anon-worthington-1880s", "milner-1852"]

MEANINGS = [  # (emblem, source, text) — as in Greenaway 1884 / Phillips 1825
    ("marigold", "greenaway-1884", "Grief"),
    ("cypress", "greenaway-1884", "Death. Mourning"),
    ("marigold-cypress", "greenaway-1884", "Despair"),
    ("rose-red", "greenaway-1884", "Love"),
    ("rose-white", "greenaway-1884", "I am worthy of you"),
    ("roses-red-white", "greenaway-1884", "Unity"),
    ("rosebud", "phillips-1825", "Young girl"),
    ("rose-full-blown", "phillips-1825", "Beauty"),
    ("rosebuds-with-full-blown-rose-placed-over", "phillips-1825", "Secrecy"),
    ("rose-yellow", "greenaway-1884", "Decrease of love. Jealousy"),
]


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("kb") / "kb.sqlite"
    conn = build(path, elliott_csv=None, verified_csv=None)
    for emblem, source, text in MEANINGS:
        conn.execute("INSERT OR IGNORE INTO emblem(id, headword) VALUES (?, ?)", (emblem, emblem))
        conn.execute("INSERT INTO meaning(emblem_id, source_id, text, language, via) VALUES (?,?,?,?,?)",
                     (emblem, source, text, "en", "test"))
    conn.commit()
    return conn


def texts(unit):
    return {c.text for c in unit.claims}


def test_combination_replaces_members(db):
    r = read_bouquet(db, Bouquet([Stem("marigold"), Stem("cypress")]), ALL_ENGLISH)
    assert [u.emblem for u in r.units] == ["marigold-cypress"]
    assert texts(r.units[0]) == {"Despair"}


def test_combination_needs_a_source_in_profile(db):
    # Phillips alone has no reading of red+white roses as a pair, so they are read singly.
    r = read_bouquet(db, Bouquet([Stem("rose-red"), Stem("rose-white")]), ["phillips-1825"])
    assert {u.emblem for u in r.units} == {"rose-red", "rose-white"}


def test_extra_stems_still_read_singly(db):
    r = read_bouquet(db, Bouquet([Stem("rose-red"), Stem("rose-white"), Stem("rose-yellow")]),
                     ALL_ENGLISH)
    assert {u.emblem for u in r.units} == {"roses-red-white", "rose-yellow"}


def test_arrangement_needs_placement(db):
    loose = read_bouquet(db, Bouquet([Stem("rosebud", count=3), Stem("rose-full-blown")]), ALL_ENGLISH)
    assert {u.emblem for u in loose.units} == {"rosebud", "rose-full-blown"}
    assert any("Secrecy" in w for w in loose.warnings)

    placed = read_bouquet(db, Bouquet([Stem("rosebud", count=3, role="under"),
                                       Stem("rose-full-blown", role="over")]), ALL_ENGLISH)
    assert [u.emblem for u in placed.units] == ["rosebuds-with-full-blown-rose-placed-over"]
    assert any("placed as 'over'" in req for req in placed.render_requirements())


def test_stripped_leaves_negate(db):
    r = read_bouquet(db, Bouquet([Stem("rose-red", leaves=False)]), ["greenaway-1884", "milner-1852"])
    assert r.units[0].negated
    assert "rose-red: stems stripped of leaves." in r.render_requirements()


def test_leaves_required_in_image_when_grammar_in_profile(db):
    r = read_bouquet(db, Bouquet([Stem("rose-red")]), ["greenaway-1884", "milner-1852"])
    assert any("show leaves" in req for req in r.render_requirements())
    no_grammar = read_bouquet(db, Bouquet([Stem("rose-red")]), ["greenaway-1884"])
    assert not any("show leaves" in req for req in no_grammar.render_requirements())


def test_rosebud_thorns_rule(db):
    r = read_bouquet(db, Bouquet([Stem("rosebud", thorns=False, leaves=True)]),
                     ["phillips-1825", "anon-worthington-1880s"])
    assert "I fear no longer; I hope." in texts(r.units[0])


def test_conflicting_pronoun_grammars_warn(db):
    r = read_bouquet(db, Bouquet([Stem("rose-red", incline="left")]),
                     ["greenaway-1884", "milner-1852", "anon-worthington-1880s"])
    assert any("disagree on the pronoun" in w for w in r.warnings)


def test_particles_and_ribbon(db):
    b = Bouquet([Stem("rose-red")], particles=[Particle("laurel-leaf", "twisted_round_bouquet")],
                ribbon_knot="left")
    r = read_bouquet(db, b, ["greenaway-1884", "milner-1852", "anon-worthington-1880s"])
    values = [e["value"] for e in r.bouquet_effects]
    assert {"text": "I am"} in values and {"pronoun": "I"} in values
