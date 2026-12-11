"""Check an LLM selection against the candidates and the knowledge base. Errors are sent back to
the model for a retry; warnings are shown with the result.

Errors: an id not in the list, a meaning that doesn't match its id (the model must copy it, which
catches wrong numbers), a flower chosen twice, no focal flower, a meaning that contradicts the message's
tone or its 'avoid' list, and flowers that combine into a contradicting meaning (marigold and
cypress together mean Despair).
Warnings: a combination the bouquet forms (red and white roses read as Unity), and other
books giving a chosen flower a contradicting meaning.
"""
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.domain.lexicon import contradicts, mentions
from app.domain.schemas import Concepts, Selection
from app.kb.retrieval import Candidate
from kb.interpret import Bouquet, Stem, read_bouquet


@dataclass
class Check:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    bad_ids: set[int] = field(default_factory=set)
    combinations: list[dict] = field(default_factory=list)


def validate(db, sel: Selection, numbered: dict[int, Candidate], concepts: Concepts) -> Check:
    ck = Check()
    seen_emblems: dict[str, int] = {}
    for p in sel.flowers:
        c = numbered.get(p.id)
        if c is None:
            ck.errors.append(f"{p.id} is not a number in the candidate list.")
            ck.bad_ids.add(p.id)
            continue
        if c.emblem_id in seen_emblems:
            ck.errors.append(f"{c.headword} is chosen twice ({seen_emblems[c.emblem_id]} and {p.id}); choose it once.")
            ck.bad_ids.add(p.id)
            continue
        if fuzz.ratio(p.meaning.lower().strip(" ."), c.text.lower().strip(" .")) < 80:
            ck.errors.append(f"{p.id} is {c.headword} - '{c.text}', not '{p.meaning}'. "
                             "Check the number, and copy the meaning exactly.")
            ck.bad_ids.add(p.id)
            continue
        seen_emblems[c.emblem_id] = p.id
        bad = contradicts(c.text, concepts.tone)
        if bad:
            ck.errors.append(f"{p.id} ({c.headword} - {c.text}) is {'/'.join(sorted(bad))}, "
                             f"which contradicts a {concepts.tone} message.")
            ck.bad_ids.add(p.id)
            continue
        hit = mentions(c.text, concepts.avoid)
        if hit:
            ck.errors.append(f"{p.id} ({c.headword} - {c.text}) expresses '{hit}', which the bouquet must avoid.")
            ck.bad_ids.add(p.id)
        if not p.why.strip():
            ck.errors.append(f"{p.id}: 'why' is empty.")
    if len([p for p in sel.flowers if p.id not in ck.bad_ids]) < 3:
        ck.errors.append("Choose at least 3 valid flowers.")
    if not any(p.role == "focal" for p in sel.flowers if p.id not in ck.bad_ids):
        ck.errors.append("Mark the 1-2 flowers carrying the main message as role 'focal'.")

    # Flowers that combine: the reading of the whole bouquet, as the 19th-century books give it.
    chosen = [numbered[p.id].emblem_id for p in sel.flowers if p.id in numbered and p.id not in ck.bad_ids]
    reading = read_bouquet(db, Bouquet([Stem(e) for e in chosen]))
    for u in reading.units:
        if u.kind == "single" or u.emblem in chosen:
            continue
        texts = sorted({cl.text for cl in u.claims})
        members = [chosen[i] for i in u.stems]
        ck.combinations.append({"emblem": u.emblem, "members": members, "meanings": texts})
        bad = set().union(*(contradicts(t, concepts.tone) for t in texts))
        if bad:
            ck.errors.append(f"Together {' and '.join(members)} mean '{texts[0]}', which contradicts the message; "
                             "drop one of them.")
        else:
            ck.warnings.append(f"Together {' and '.join(members)} read as '{'; '.join(texts)}'.")

    # Other books may read a chosen flower differently.
    for emblem in chosen:
        others = [r[0] for r in db.execute(
            "SELECT DISTINCT text FROM meaning WHERE emblem_id = ? AND verified_original = 1", (emblem,))]
        clash = [t for t in others if contradicts(t, concepts.tone)]
        if clash:
            ck.warnings.append(f"{emblem}: some books also give '{clash[0]}'.")
    return ck
