"""Read a bouquet as a whole: flower meanings are not independent.

A bouquet is read in three passes, using only the sources in the chosen profile:

1. Combinations and arrangements. A set of stems that forms a known combination
   (marigold + cypress) is read as that combination. With mode 'replaces', the
   members are not also read on their own. Arrangements also need the stems'
   placement roles (rosebuds *under* a full-blown rose); when the right stems are
   present but their placement is not specified, a warning says what the
   arrangement would read as.
2. Single stems, for everything not consumed by step 1.
3. Presentation grammar. Stem rules (leaves, thorns, reversal, inclination) and
   bouquet rules (ribbon knot, particles) adjust the reading.

The same reading drives the image: `render_requirements()` lists what the picture
must show (or avoid) for the bouquet to say what was read, e.g. leaves left on
stems because a stripped stem negates its meaning in one of the profile's sources.

The flower-selection step should call `read_bouquet` on its candidate bouquet and
compare the reading with the intended message, so that accidental combinations and
negations are caught before rendering.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field


@dataclass
class Stem:
    emblem: str
    count: int = 1
    leaves: bool | None = None       # None = not specified
    thorns: bool | None = None
    reversed: bool = False
    incline: str | None = None       # 'left' | 'right'
    role: str | None = None          # arrangement position: centre, surround, over, under, ground
    worn_on: str | None = None       # head | breast | heart (for worn flowers)


@dataclass
class Particle:
    emblem: str                      # e.g. 'laurel-leaf'
    placement: str                   # twisted_round_bouquet | in_bouquet | round_bouquet
    folded: bool = False


@dataclass
class Bouquet:
    stems: list[Stem]
    particles: list[Particle] = field(default_factory=list)
    ribbon_knot: str | None = None   # 'left' | 'front'


@dataclass
class Claim:
    source_id: str
    text: str
    qualifier: str | None = None
    polarity: str = "unreviewed"
    via: str = ""


@dataclass
class Unit:
    kind: str                        # single | combination | arrangement
    emblem: str
    stems: list[int]                 # indices into Bouquet.stems
    claims: list[Claim]
    effects: list[dict] = field(default_factory=list)

    @property
    def negated(self) -> bool:
        return any(e["effect"] in ("negate", "invert") for e in self.effects)


@dataclass
class Reading:
    units: list[Unit]
    bouquet_effects: list[dict]
    warnings: list[str]
    requirements: list[str]

    def render_requirements(self) -> list[str]:
        return self.requirements


def _matches(stem_emblem: str, member: str) -> bool:
    """A stem matches a member exactly, or as a variant of it ('rose-red' is a 'rose')."""
    return stem_emblem == member or stem_emblem.startswith(member + "-")


def _claims(db, emblem, profile):
    q = "SELECT source_id, text, qualifier, polarity, via FROM meaning WHERE emblem_id = ?"
    args = [emblem]
    if profile:
        q += f" AND source_id IN ({','.join('?' * len(profile))})"
        args += list(profile)
    return [Claim(*r) for r in db.execute(q + " ORDER BY source_id", args)]


def _combinations(db):
    combos = {}
    for cid, kind, mode, member, role, min_count in db.execute(
            "SELECT m.combination_id, e.kind, COALESCE(r.mode, 'replaces'), m.member_id, m.role, m.min_count "
            "FROM combination_member m JOIN emblem e ON e.id = m.combination_id "
            "LEFT JOIN combination_rule r ON r.combination_id = m.combination_id"):
        c = combos.setdefault(cid, {"kind": kind, "mode": mode, "members": []})
        c["members"].append((member, role, min_count))
    # Larger combinations first, so they win over their sub-combinations.
    return sorted(combos.items(), key=lambda kv: -len(kv[1]["members"]))


def _rules(db, profile, scope):
    q = ("SELECT id, source_id, kind, applies_to, condition, effect, effect_value, renderable, quote "
         "FROM grammar_rule WHERE scope = ?")
    args = [scope]
    if profile:
        q += f" AND source_id IN ({','.join('?' * len(profile))})"
        args += list(profile)
    keys = ("id", "source_id", "kind", "applies_to", "condition", "effect", "effect_value", "renderable", "quote")
    rules = []
    for r in db.execute(q, args):
        d = dict(zip(keys, r))
        d["condition"] = json.loads(d["condition"])
        d["effect_value"] = json.loads(d["effect_value"]) if d["effect_value"] else None
        rules.append(d)
    return rules


def _condition_holds(cond: dict, obj) -> bool:
    for key, want in cond.items():
        have = getattr(obj, key, None)
        if have is None:
            return False
        if isinstance(want, list) and have not in want:
            return False
        if not isinstance(want, list) and have != want:
            return False
    return True


def read_bouquet(db: sqlite3.Connection, bouquet: Bouquet, profile: list[str] | None = None) -> Reading:
    units, warnings, requirements = [], [], []
    consumed: set[int] = set()

    # 1. Combinations and arrangements.
    for cid, c in _combinations(db):
        claims = _claims(db, cid, profile)
        if not claims:
            continue                                   # no source in the profile reads it
        def free(member, min_count, taken):
            return [i for i, s in enumerate(bouquet.stems)
                    if i not in consumed and i not in taken and _matches(s.emblem, member)
                    and s.count >= min_count]

        picked = []
        for member, role, min_count in c["members"]:
            cand = free(member, min_count, picked)
            if c["kind"] == "arrangement":
                cand = [i for i in cand if bouquet.stems[i].role == role]
            if not cand:
                break
            picked.append(cand[0])
        else:
            units.append(Unit(c["kind"], cid, picked, claims))
            if c["mode"] == "replaces":
                consumed.update(picked)
            continue
        # All the stems an arrangement needs are present, but not placed as it requires.
        present = []
        for member, _, min_count in c["members"]:
            cand = free(member, min_count, present)
            if not cand:
                break
            present.append(cand[0])
        if c["kind"] == "arrangement" and len(present) == len(c["members"]):
            texts = "; ".join(sorted({cl.text for cl in claims}))
            spec = ", ".join(f"{m} as {r}" for m, r, _ in c["members"])
            warnings.append(f"Stems for arrangement '{cid}' are present without placement. "
                            f"Arranged ({spec}) they would read: {texts}.")

    # 2. Single stems not consumed by a combination.
    for i, s in enumerate(bouquet.stems):
        if i in consumed:
            continue
        claims = _claims(db, s.emblem, profile)
        if not claims:
            warnings.append(f"No meaning for '{s.emblem}' in the selected sources.")
        units.append(Unit("single", s.emblem, [i], claims))

    # 3a. Stem grammar.
    stem_rules = _rules(db, profile, "stem")
    for u in units:
        for i in u.stems:
            s = bouquet.stems[i]
            for r in stem_rules:
                if r["applies_to"] and not _matches(s.emblem, r["applies_to"]):
                    continue
                if _condition_holds(r["condition"], s):
                    u.effects.append({"rule": r["id"], "source": r["source_id"], "effect": r["effect"],
                                      "value": r["effect_value"], "stem": i})
        replaced = [e for e in u.effects if e["effect"] == "replace" and e["value"].get("text")]
        for e in replaced:
            u.claims.append(Claim(e["source"], e["value"]["text"], f"by rule {e['rule']}", via="grammar"))
        pronouns = {e["value"]["pronoun"] for e in u.effects if e["effect"] == "pronoun"}
        if len(pronouns) > 1:
            warnings.append(f"'{u.emblem}': sources disagree on the pronoun ({', '.join(sorted(pronouns))}); "
                            "inclining a flower means opposite things in different books.")

    # 3b. Bouquet grammar: ribbon knot and particles.
    bouquet_effects = []
    for r in _rules(db, profile, "bouquet"):
        if r["kind"] == "ribbon" and _condition_holds(r["condition"], bouquet):
            bouquet_effects.append({"rule": r["id"], "source": r["source_id"], "effect": r["effect"],
                                    "value": r["effect_value"]})
        if r["kind"] == "particle":
            for p in bouquet.particles:
                if _matches(p.emblem, r["applies_to"] or "") and _condition_holds(r["condition"], p):
                    bouquet_effects.append({"rule": r["id"], "source": r["source_id"], "effect": "particle",
                                            "value": r["effect_value"], "particle": p.emblem})

    # Image requirements implied by the grammar of the profile.
    all_stem_rules = {r["id"]: r for r in stem_rules}
    negating_foliage = [r for r in all_stem_rules.values()
                        if r["kind"] == "foliage" and r["effect"] == "negate" and r["condition"].get("leaves") is False]
    inverting = [r for r in all_stem_rules.values() if r["effect"] == "invert"]
    for u in units:
        for i in u.stems:
            s = bouquet.stems[i]
            if negating_foliage and s.leaves is not False:
                requirements.append(f"{s.emblem}: show leaves on the stems (stripped stems negate the "
                                    f"meaning per {negating_foliage[0]['source_id']}).")
                if s.leaves is None:
                    warnings.append(f"'{s.emblem}': leaves not specified; assuming leaves are kept.")
            if s.leaves is False:
                requirements.append(f"{s.emblem}: stems stripped of leaves.")
            if inverting and not s.reversed:
                requirements.append(f"{s.emblem}: heads upright (a reversed flower contradicts its meaning "
                                    f"per {inverting[0]['source_id']}).")
            if s.thorns is False:
                requirements.append(f"{s.emblem}: thorns removed.")
            if s.incline:
                requirements.append(f"{s.emblem}: inclined to the {s.incline}.")
            if s.role and u.kind == "arrangement":
                requirements.append(f"{s.emblem}: placed as '{s.role}' in the arrangement ({u.emblem}).")
    for p in bouquet.particles:
        requirements.append(f"{p.emblem}: {p.placement.replace('_', ' ')}{' (folded)' if p.folded else ''}.")
    if bouquet.ribbon_knot:
        requirements.append(f"Ribbon knot at the {bouquet.ribbon_knot}.")

    return Reading(units, bouquet_effects, warnings, list(dict.fromkeys(requirements)))
