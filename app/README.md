# The bouquet app

The plan and milestones (M0–M6) are in `research/app-architecture.md`.

## Status

| Milestone | State |
|---|---|
| **M0** image model | Harness ready (`scripts/bench_image.py`, `research/m0-image-benchmark.md`). **The run needs the Apple Silicon Mac.** |
| **M1** knowledge base + retrieval | **Done.** Hybrid retrieval over the verified meanings; results below. |
| **M2** selection (LLM) | **Code done and tested with a scripted LLM; the real-model evaluation is still to run** (see below). |
| M3 web skeleton | next (fake image generator is ready) |

## Layout
```
app/config.py              settings from LOF_* env vars (KB path, Ollama URL, embed model, image backend)
app/kb/db.py               open the KB with sqlite-vec
app/kb/index.py            build the search index into the KB (python -m app.kb.index)
app/kb/retrieval.py        retrieve(message or concept list) -> candidates with citations
app/providers/embed/       Embedder: ollama (bge-m3), hashing (tests), on-disk cache
app/providers/image/       ImageGenerator: base types, fake (Intel/tests); mflux adapter in M4
app/providers/llm/         LLMProvider: ollama (JSON-schema output), scripted (tests)
app/domain/schemas.py      Concepts, Pick, Selection: the LLM's required output formats
app/domain/prompts.py      the two prompts (PROMPT_VERSION)
app/domain/lexicon.py      hostile / sad meaning words, by message tone
app/domain/validation.py   checks on a selection (errors go back to the LLM; warnings go to the user)
app/domain/selection.py    select_bouquet(): the M2 pipeline
scripts/eval_selection.py  run the pipeline on one message or on the golden set
app/eval/messages.yaml     retrieval golden set
scripts/eval_retrieval.py  hits@N for keyword / vector / hybrid
scripts/bench_image.py     M0 benchmark
```

## Running

```sh
uv run python kb/build.py              # data/kb.sqlite (see DATA.md)
ollama pull bge-m3                     # multilingual embedder, MIT licence, about 1.2 GB
uv run python -m app.kb.index          # search index: about 75 s on the Intel CPU the first time, then cached
uv run python scripts/eval_retrieval.py
uv run pytest
```

The index holds only meanings verified against the original books (`verified_original = 1`). The same meaning printed by several sources becomes one candidate, carrying every citation ("attested in N sources").

## M1 retrieval results (2026-12-11, Intel CPU, bge-m3)

The index has 1,886 candidates (flower plus meaning) from 4,291 verified citations. Each of the 22 golden messages is scored by counting how many of its top N candidates have an appropriate meaning:

| | keyword (FTS5) | vector (bge-m3) | hybrid (RRF) |
|---|---|---|---|
| mean hits@10 | 3.5 | 3.0 | **4.3** |
| mean hits@30 | 6.4 | 6.6 | **8.1** |

- **Pass rate:** with at least 3 hits required, hybrid passes 16/22 messages at top 10 and 19/22 at top 30.
- **Splitting the message helps.** Retrieval runs on the whole message and on each sentence or clause, then fuses the results. That's why "I'm sorry. Please forgive me." finds purple hyacinth = "I am sorry", lilac sultan = "I forgive you" and others.
- **What fails, and the fix for M2.** Messages that never name the concept fail: "Will you marry me?", "Get well soon", "betrayed me". Raw-message embeddings echo the message's phrasing, so "Will you marry me?" returns "Will you dance with me?". The same function given a concept list instead works well:
  - ["love", "marriage", "devotion", "fidelity"] returns lime = Conjugal fidelity, ivy = Friendship, fidelity, marriage, and lemon blossom = Fidelity in love.
  - ["betrayal", "deceit", "anger"] returns Judas tree = Betrayal, dogsbane = Deceit, falsehood, and white catchfly = Betrayed.
  - **So M2 should first have the LLM turn the message into 3–6 concepts** (including the unstated ones), retrieve on those plus the message, and then choose among the candidates.
- **French meanings** (353, from La Tour and Delachénaye) are retrieved through the multilingual embedder; "Je vous aime" works. They still need English glosses for display (`meaning.text_english` is empty).

## M2 selection

`select_bouquet(db, embedder, llm, message)`:
1. **Concepts (LLM).** The LLM returns 2–6 concepts the bouquet should carry, including ones the message only implies, plus the message's tone (positive, sympathetic, negative or mixed) and feelings to avoid.
2. **Retrieval.** It searches on the message plus each concept and keeps the top 40 candidates. Every query's best results are kept, so one broad concept ("love") can't crowd out the rest.
3. **Selection (LLM).** The model sees numbered candidates, as "flower - meaning [n sources]", and returns 3–7 picks, each with a role, a one-sentence why, and **a copy of the meaning**.
4. **Validation.** It rejects:
   - numbers not in the list;
   - a copied meaning that doesn't match the number (this catches wrong numbers);
   - a flower chosen twice, or no focal flower;
   - a meaning that contradicts the tone (`lexicon.py`: hostile words are barred from positive and sympathetic messages, sad words from positive ones);
   - a meaning on the avoid list;
   - flowers that together read as a contradicting combination (via `kb.interpret`, so marigold + cypress = Despair).
   The errors go back to the model for up to 2 retries. After that, any invalid picks are dropped, as long as at least 3 valid ones remain. Harmless combinations (red + white roses = Unity), and other books giving a chosen flower a contradicting meaning, become warnings for the result page.

The result (`BouquetSelection`) holds only knowledge-base rows: each flower's meaning, its citations with scan links, the LLM's why, the warnings, attempts and timings.

**Status (2026-12-12):**
- **Tests:** they cover the happy path, a retry after invented and contradicting picks, repair, unparseable replies, each validation rule and the lexicon (`tests/test_selection.py`, no Ollama needed).
- **Golden set:** 34 messages (`app/eval/messages.yaml`; the plan asks for 30–50).
- **Real-model run:** not done yet.
  - The target model, `qwen3.5:9b`, needs a newer Ollama than this Mac's 0.5.4.
  - One trial with `mistral` (Mistral 7B, which this Ollama can run) worked end to end but showed the gaps the later changes fix: wrong tone, every flower marked greenery, and "why" lines built on modern lore. That led to the meaning-copy check, the focal rule and the grounding rule.
  - One message took about 5 minutes on the Intel CPU (two LLM calls plus retries).
  - A 6-message mistral run was stopped because the Mac ran out of memory.
- **To finish M2:**
  1. Update Ollama (in its menu-bar app) and run `ollama pull qwen3.5:9b`.
  2. Run `uv run python scripts/eval_selection.py` with little else open, or on the Apple Silicon Mac, where it should take seconds per message.
  3. Record the summary here: valid, sensible, first-attempt clean, invented ids, and seconds per message.
- **Selection cache:** planned for M3. The key will be message + KB fingerprint + model + prompt version.
