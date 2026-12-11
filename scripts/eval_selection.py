#!/usr/bin/env python3
"""M2: run the selection pipeline (concepts -> retrieval -> LLM selection -> validation) on the
golden set or on one message, and check the results.

    LOF_LLM_MODEL=mistral uv run python scripts/eval_selection.py -m "Will you marry me?"
    uv run python scripts/eval_selection.py                 # whole golden set (slow on CPU)
    uv run python scripts/eval_selection.py --limit 5

Per message: valid (a selection passed validation, possibly after retries), no invented ids
(guaranteed by validation; first-attempt problems are counted to judge the model), and sensible:
at least one chosen meaning contains an `expect` word from app/eval/messages.yaml. Results are
written to data/eval/selection-<model>-<time>.json.
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import get_settings  # noqa: E402
from app.domain.selection import SelectionError, select_bouquet  # noqa: E402
from app.kb.db import connect  # noqa: E402
from app.kb.retrieval import check_index  # noqa: E402
from app.providers.embed import make_embedder  # noqa: E402
from app.providers.llm import make_llm  # noqa: E402


def show(r):
    c = r.concepts
    print(f"   concepts: {', '.join(c['concepts'])}  (tone {c['tone']}; avoid {', '.join(c['avoid']) or '-'})")
    for f in r.flowers:
        lang = " [fr]" if f.language == "fr" else ""
        print(f"   - {f.role:8} {f.headword} = {f.meaning}{lang}  ({f.n_sources} src)  — {f.why}")
    print(f"   note: {r.note}")
    for w in r.warnings:
        print(f"   ! {w}")
    print(f"   attempts {r.attempts}{' (repaired)' if r.repaired else ''}; first-attempt errors: "
          f"{len(r.first_attempt_errors)}; {r.seconds['total']}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-m", "--message", help="run one message instead of the golden set")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    s = get_settings()
    db, emb, llm = connect(s.kb_db), make_embedder(s), make_llm(s)
    check_index(db, emb)
    if a.message:
        show(select_bouquet(db, emb, llm, a.message))
        return 0
    items = yaml.safe_load((ROOT / "app/eval/messages.yaml").read_text())[: a.limit]
    results, t0 = [], time.time()
    for i, item in enumerate(items, 1):
        msg, expect = item["message"], [e.lower() for e in item["expect"]]
        print(f"[{i}/{len(items)}] {msg}", flush=True)
        try:
            r = select_bouquet(db, emb, llm, msg)
        except SelectionError as e:
            print(f"   FAILED: {e}")
            results.append({"message": msg, "valid": False, "error": str(e)})
            continue
        show(r)
        sensible = sum(any(e in f.meaning.lower() for e in expect) for f in r.flowers)
        invented = sum("not a number in the candidate list" in e for e in r.first_attempt_errors)
        results.append({"message": msg, "valid": True, "sensible_hits": sensible, "invented_first": invented,
                        **r.to_dict()})
    ok = [x for x in results if x["valid"]]
    summary = {
        "llm": llm.model_id, "n": len(results), "valid": len(ok),
        "sensible": sum(x["sensible_hits"] >= 1 for x in ok),
        "first_attempt_clean": sum(not x["first_attempt_errors"] for x in ok),
        "invented_ids_first_attempt": sum(x["invented_first"] for x in ok),
        "repaired": sum(x["repaired"] for x in ok),
        "mean_seconds": round(sum(x["seconds"]["total"] for x in ok) / max(1, len(ok)), 1),
        "wall_minutes": round((time.time() - t0) / 60, 1)}
    print("\n" + json.dumps(summary, indent=1))
    out = ROOT / "data/eval" / f"selection-{llm.model_id.replace(':', '_')}-{datetime.now():%Y%m%d-%H%M}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=1, ensure_ascii=False, default=str))
    print(out)
    return 0 if summary["valid"] == summary["n"] else 1


if __name__ == "__main__":
    sys.exit(main())
