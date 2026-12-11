"""Message in, bouquet out: concepts (LLM) -> candidates (retrieval) -> selection (LLM) ->
validation, with retries. Every flower and meaning in the result is a knowledge-base row with
citations; the LLM only chooses among numbered candidates."""
import time
from dataclasses import asdict, dataclass, field

from app.domain import prompts
from app.domain.schemas import Concepts, Selection
from app.domain.validation import validate
from app.kb.retrieval import Candidate, retrieve
from app.providers.llm.base import LLMError


class SelectionError(RuntimeError):
    pass


@dataclass
class ChosenFlower:
    emblem_id: str
    headword: str
    meaning: str
    language: str
    role: str
    why: str
    n_sources: int
    citations: list[dict]


@dataclass
class BouquetSelection:
    message: str
    concepts: dict
    flowers: list[ChosenFlower]
    note: str
    combinations: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    attempts: int = 1
    repaired: bool = False
    first_attempt_errors: list[str] = field(default_factory=list)
    n_candidates: int = 0
    seconds: dict = field(default_factory=dict)
    llm: str = ""
    prompt_version: str = prompts.PROMPT_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


def candidate_line(n: int, c: Candidate) -> str:
    lang = " [French]" if c.language == "fr" else ""
    return f"{n}. {c.headword} - {c.text}{lang} [{c.n_sources} source{'s' * (c.n_sources > 1)}]"


def select_bouquet(db, embedder, llm, message: str, k: int = 40, retries: int = 2) -> BouquetSelection:
    t = {"start": time.time()}
    concepts = llm.complete_json(prompts.CONCEPTS_SYSTEM, prompts.concepts_user(message), Concepts)
    t["concepts"] = time.time()

    cands = retrieve(db, embedder, [message, *concepts.concepts], k=k)
    numbered = dict(enumerate(cands, start=1))
    lines = [candidate_line(n, c) for n, c in numbered.items()]
    t["retrieve"] = time.time()

    errors: list[str] | None = None
    first_errors: list[str] = []
    sel, ck = None, None
    for attempt in range(1, retries + 2):
        try:
            sel = llm.complete_json(prompts.SELECT_SYSTEM, prompts.select_user(message, concepts, lines, errors),
                                    Selection)
        except LLMError as e:
            errors, sel = [f"The reply was not valid JSON for the schema: {e}"], None
        else:
            ck = validate(db, sel, numbered, concepts)
            errors = ck.errors
        if attempt == 1:
            first_errors = list(errors or [])
        if not errors:
            break
    repaired = False
    if errors:
        # Last resort: keep the valid picks if at least three remain.
        if sel is None or ck is None or len([p for p in sel.flowers if p.id not in ck.bad_ids]) < 3:
            raise SelectionError(f"no valid selection after {attempt} attempts: {errors}")
        kept = [p for p in sel.flowers if p.id not in ck.bad_ids]
        if not any(p.role == "focal" for p in kept):
            kept[0] = kept[0].model_copy(update={"role": "focal"})
        sel = Selection(flowers=kept, note=sel.note)
        ck = validate(db, sel, numbered, concepts)
        if ck.errors:
            raise SelectionError(f"no valid selection after {attempt} attempts: {ck.errors}")
        repaired = True
    t["select"] = time.time()

    flowers = []
    for p in sel.flowers:
        c = numbered[p.id]
        flowers.append(ChosenFlower(c.emblem_id, c.headword, c.text, c.language, p.role, p.why.strip(),
                                    c.n_sources, c.citations))
    return BouquetSelection(
        message=message, concepts=concepts.model_dump(), flowers=flowers, note=sel.note.strip(),
        combinations=ck.combinations, warnings=ck.warnings, attempts=attempt, repaired=repaired,
        first_attempt_errors=first_errors, n_candidates=len(cands), llm=llm.model_id,
        seconds={"concepts": round(t["concepts"] - t["start"], 1), "retrieve": round(t["retrieve"] - t["concepts"], 1),
                 "select": round(t["select"] - t["retrieve"], 1), "total": round(t["select"] - t["start"], 1)})
