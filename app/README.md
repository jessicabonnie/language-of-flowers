# The bouquet app

The plan and milestones (M0–M6) are in `research/app-architecture.md`.

## Status

| Milestone | State |
|---|---|
| **M0** image model | Harness ready (`scripts/bench_image.py`, `research/m0-image-benchmark.md`). **The run needs the Apple Silicon Mac.** |
| **M1** knowledge base + retrieval | **Done.** Hybrid retrieval over the verified meanings; results below. |
| M2 selection (LLM) | next |
| M3 web skeleton | next (fake image generator is ready) |

## Layout
```
app/config.py              settings from LOF_* env vars (KB path, Ollama URL, embed model, image backend)
app/kb/db.py               open the KB with sqlite-vec
app/kb/index.py            build the search index into the KB (python -m app.kb.index)
app/kb/retrieval.py        retrieve(message or concept list) -> candidates with citations
app/providers/embed/       Embedder: ollama (bge-m3), hashing (tests), on-disk cache
app/providers/image/       ImageGenerator: base types, fake (Intel/tests); mflux adapter in M4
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
