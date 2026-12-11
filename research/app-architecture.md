# App Architecture: Language of Flowers (local-first v1)

*Researched 2026-12-11. Version 1 runs entirely locally on macOS, with no hosted model APIs.*

---

## 0. Important hardware finding: this machine is an Intel Mac

Running `sysctl` on the development machine shows an **Intel Core i7-9750H with 16 GB RAM**, which is a 2019 Intel MacBook Pro. It is **not** Apple Silicon. That matters for every model-serving choice:

| Tool | Intel Mac status |
|---|---|
| MLX / mlx-lm / mflux | **Not supported.** MLX is Apple Silicon only. |
| Ollama | Runs, but **CPU only** ([Ollama macOS docs](https://docs.ollama.com/macos)). Small models (3–9B, Q4) are usable at a few tokens/s. |
| PyTorch (diffusers, ComfyUI, InvokeAI) | **2.2.x is the last official macOS x86_64 build** ([PyTorch deprecation notice](https://dev-discuss.pytorch.org/t/pytorch-macos-x86-builds-deprecation-starting-january-2024/1690)). Current diffusion models need newer torch, so in practice this does not work. |
| ComfyUI Desktop | Requires Apple Silicon (M1+) ([ComfyUI docs](https://docs.comfy.org/installation/desktop/macos)). |
| Draw Things | Apple Silicon app. |

**Implication:** this Intel Mac can develop the web app, backend, knowledge base, and LLM step (CPU-only Ollama with a small model). It **cannot realistically render bouquets** with a modern diffusion model; expect many minutes per image on CPU, if it runs at all. Two options:

1. **Recommended:** treat an **Apple Silicon Mac (M1 Pro or later, at least 32 GB)** as the v1 runtime target. Develop on the Intel Mac with the image service stubbed out (the `ImageGenerator` interface below includes a `FakeImageGenerator` that returns placeholder art).
2. If Apple Silicon is unavailable, run the image service on another local machine with an NVIDIA GPU (same ComfyUI API, `device=cuda`) over the LAN. That is still "local", just not on the same box.

Everything below assumes Apple Silicon for the runtime machine, and calls out the Intel-dev path where it differs.

---

## 1. Overall architecture

```
 Browser (HTMX + Jinja pages)
     │  POST /bouquets  {message}
     │  GET  /bouquets/{id}/events   (SSE progress stream)
     ▼
 FastAPI backend  ─────────────────────────────────────────────
     │ 1. Retrieve       → Knowledge base (SQLite + sqlite-vec)
     │ 2. Select/explain → LLMProvider     (Ollama, JSON schema)
     │ 3. Validate       → backend checks every flower_id/meaning_id exists in KB
     │ 4. Compose prompt → PromptBuilder   (deterministic, from KB visual descriptors)
     │ 5. Enqueue render → Job queue (in-process worker, SQLite-backed job table)
     │ 6. Render         → ImageGenerator  (mflux in-process, or ComfyUI HTTP/WS)
     │ 7. Cache & store  → data/renders/{hash}.png + bouquet row
     ▼
 Result page: bouquet image + per-flower legend (meaning, colour, source citation)
```

### Request flow

1. **User submits** a message ("I'm sorry, and I still love you").
2. **Retrieval (about 50 ms).** Embed the message with a small local embedding model and get the top ~30 candidate *meanings* from the vector index, plus keyword/FTS5 hits. Candidates are rows from the KB (flower + colour variant + meaning + source), never free text.
3. **LLM selection (about 3–15 s on Apple Silicon).** The LLM receives the user message plus the candidate list (ids, meanings, short source info) and returns **structured JSON**: 3–7 flowers, each with `meaning_id`, a role (focal/filler/greenery), and a one-sentence explanation of why it fits. The LLM chooses only from the supplied ids. That keeps the citations grounded and blocks invented flower meanings.
4. **Validation.** The backend rejects unknown ids, removes contradictory picks (for example yellow rose "jealousy / decrease of love" in an apology bouquet, unless intended), and enforces count limits. On failure it retries once with the error message.
5. **Immediate response.** The page renders the **legend right away**, since the meanings and citations come from the KB, with an image placeholder and progress bar.
6. **Image job.** The `PromptBuilder` turns the selection into an image prompt using curated per-species *visual descriptors* stored in the KB ("Rosa 'Damask', pink, loosely double, 5 cm blooms…"), not LLM prose. That gives better species fidelity and is reproducible. Composition guidance (focal-centre placement, Victorian tussie-mussie or posy styles) comes from the composition research and lives in templates.
7. **Progress** streams over **SSE**: `queued → retrieving → selecting → rendering (step 3/8) → done`.
8. **Done.** The image is stored, and the SSE `done` event swaps in the `<img>` (HTMX `sse-swap`).

### Job queue

- Image generation is slow (10–90 s) and **GPU-bound, so only one job can run at a time** on a Mac. A distributed queue (Celery/Redis) is overkill.
- v1 design: a `jobs` table in SQLite (`id, status, payload_json, progress, error, created_at`) plus **one asyncio worker task** started in FastAPI's lifespan. It runs the blocking generator in a thread (`asyncio.to_thread`) and publishes progress to an in-memory `asyncio.Queue` per job that the SSE endpoint reads. Because state lives in SQLite, a restart can re-queue `running` jobs.
- If a job queue library is wanted later: **arq** (Redis) or **Procrastinate** (Postgres) are drop-in upgrades when hosted.

### SSE vs WebSockets

Use **SSE**. Progress only flows server→client. SSE works over plain HTTP, reconnects automatically, and HTMX has an SSE extension. FastAPI can use `sse-starlette`'s `EventSourceResponse`. WebSockets add nothing here.

### Caching

- **Selection cache:** key = `sha256(normalized_message + kb_version + llm_model + prompt_version)` → selection JSON. Identical messages skip the LLM.
- **Render cache:** key = `sha256(image_prompt + negative + model_id + lora_ids + seed + width + height + steps)` → PNG path. The same flowers and seed give the same image instantly.
- Store renders as files under `data/renders/` with metadata in SQLite. Keep a "regenerate" button that bumps the seed.
- Optionally **pre-warm** popular emotions (love, grief, gratitude, apology, friendship) offline.

---

## 2. Local LLM serving on Apple Silicon

| Option | Pros | Cons | Structured output |
|---|---|---|---|
| **Ollama** (recommended) | One install; background daemon; model pulls by tag; OpenAI-compatible and native REST; good Python client; an **MLX backend in preview since March 2026** ([Ollama blog](https://ollama.com/blog)); runs CPU-only on Intel Macs | Less control over sampling and quantization than raw llama.cpp; MLX backend model coverage was initially limited | **Yes:** pass a JSON Schema in `format` (native) or `response_format` (OpenAI-compatible) ([docs](https://docs.ollama.com/capabilities/structured-outputs)). Works directly with `PydanticModel.model_json_schema()`. |
| **llama.cpp `llama-server`** | Max control; GBNF grammars and `json_schema`; Metal; smallest footprint | You manage GGUF files and flags yourself | Yes (grammar / JSON-schema constrained decoding) |
| **LM Studio** | Nice GUI for trying models; serves both GGUF and MLX; OpenAI-compatible server | GUI app, so less suitable as an unattended service dependency; licence terms for commercial/workplace use should be checked before redistribution | Yes (`response_format` JSON schema) |
| **mlx-lm** | Fastest on Apple Silicon; pure Python; easy to fine-tune (LoRA) | Apple Silicon only; constrained decoding needs an add-on library (e.g. Outlines) | Via Outlines or similar |

**Recommendation:** use **Ollama** for v1 because it's simple, works on both the Intel dev box and Apple Silicon, and has native JSON-schema output. Hide it behind an `LLMProvider` interface that talks the **OpenAI-compatible chat API**, so LM Studio, llama-server, mlx-lm's server, or a hosted API can be swapped in by changing a base URL.

### Models (open weights, late 2026), by unified memory

The task is small: pick and justify flowers from a supplied candidate list. Mid-size instruction models do it well, so frontier scale is not needed.

| RAM | Recommended | Notes |
|---|---|---|
| **16 GB** (incl. this Intel Mac, CPU-only) | **Qwen3.5-9B** (Q4, ~6 GB) or **Gemma 4 E4B** | The image model must also fit, so on 16 GB Apple Silicon unload the LLM before rendering (Ollama `keep_alive: 0`). |
| **32 GB** | **Qwen3.5-35B-A3B** (MoE, 3B active, Q4 ≈ 20 GB) or **Gemma 4 26B MoE** (3.8B active) | MoE models are fast on Macs because only ~3–4B params are active per token. Qwen3.5-35B-A3B was the first model on Ollama's MLX backend. Still unload before rendering. |
| **64 GB+** | **Qwen3.5-27B** dense or **Gemma 4 31B** (Q4–Q8), with both LLM and image model resident | No model swapping, so the lowest latency. |

Licences: the Qwen3.5 family is Apache 2.0 ([Alibaba](https://www.alibabagroup.com/document-1960233590314762240)), and Gemma 4 is Apache 2.0 ([Google](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/)). Both permit commercial sharing later.

**Disable "thinking" mode** for the selection call, or give it a small budget. It adds latency, and the task is constrained enough without it.

**Embeddings** for retrieval: a small local model such as `nomic-embed-text`, `embeddinggemma`, or `bge-m3` / `Qwen3-Embedding-0.6B` via Ollama's `/api/embed`. It's small (<1 GB) and runs fine on CPU, so it works on the Intel Mac too. The KB is only a few thousand rows, so embed it once at build time.

---

## 3. Local image generation on Apple Silicon

### Serving options

| Option | How to drive it | Strengths | Weaknesses |
|---|---|---|---|
| **mflux** (MLX) (recommended for v1) | **Python library in-process** (`from mflux.models.z_image import ZImageTurbo; model.generate_image(...)`), or CLI | Native MLX, fastest on Macs; 4/8-bit quantization; supports **Z-Image (6B), FLUX.2 (4B/9B), Qwen-Image**, FLUX.1, and more; **multi-LoRA**, LoRA training, **ControlNet** (Union for Z-Image/Qwen-Image), in-context/multi-reference editing, inpainting, depth, upscaling ([repo](https://github.com/filipstrand/mflux)); MIT licence | Apple Silicon only; no node graph; regional prompting is less developed than in ComfyUI |
| **ComfyUI** (API mode) | Export the workflow as **API-format JSON**, `POST /prompt` → `prompt_id`, listen on `ws://…/ws` for `executing` / `progress` / `executed`, fetch via `/history/{id}` + `/view` ([routes](https://docs.comfy.org/development/comfyui-server/comms_routes)) | Biggest ecosystem: regional prompting, IP-Adapter, ControlNet, inpaint and upscale chains; the same workflow JSON runs on CUDA if hosted later | PyTorch-MPS is slower than MLX on Macs; separate process to manage; custom nodes add dependency churn |
| **diffusers + MPS** | In-process Python | Most flexible for research and experimentation | Slowest on Mac; MPS has op gaps and memory spikes; you write the plumbing |
| **Draw Things** | App exposes an A1111-style HTTP API (`/sdapi/v1/txt2img`, port 7860) and gRPC | Very well-optimized Metal; GUI | Closed app; API documented mainly by the community; hard to script reliably as a dependency |
| **InvokeAI** | REST API + node workflows | Polished UI, canvas/regional control | Heavy; API is less convenient than ComfyUI for automation |

**Recommendation:** start with **mflux in-process** for v1. It's the simplest and fastest option, with no extra server. Keep the **ComfyUI adapter** as the second implementation of `ImageGenerator`, for when you need regional prompting (assigning specific flowers to specific regions) or for later hosting on NVIDIA. Prototype composition experiments in ComfyUI's GUI, then export the API JSON into `services/image/workflows/`.

### Models and licences (important for sharing later)

| Model | Size | Licence | Fit for this app |
|---|---|---|---|
| **Z-Image-Turbo** (Tongyi-MAI) | 6B, ~9 steps | **Apache 2.0** ([HF card](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo)) | **Default pick.** Strong photorealism, fast, commercially shareable, LoRA + ControlNet in mflux. 4-bit is ~3 GB of weights. |
| **FLUX.2 [klein] 4B** | 4B, 4 steps | **Apache 2.0** ([BFL](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence)) | Fastest. Supports multi-reference editing, which is useful for giving species reference photos. Good fallback or second option. |
| FLUX.2 [klein] 9B | 9B | **FLUX Non-Commercial License** | Avoid if the app may be shared commercially. |
| FLUX.1 [dev] / Krea | 12B | Non-commercial | Avoid for the same reason. |
| **Qwen-Image** | 20B, ~20+ steps | Apache 2.0 | Best prompt adherence for many-object scenes, but slow (~3 min/image at 8-bit on an M-series Mac per a community card) and large (34 GB 8-bit download). Only for 64 GB+ machines. |

Rule of thumb: **only use Apache/MIT-licensed weights (and LoRAs trained on licensable data) in the shipped app.** Record `model_id` + licence in the render metadata.

### Expected speed (Apple Silicon, quantized, ~1024×1024 unless noted)

These are rough, community-reported numbers, so benchmark on the target machine in M1:
- FLUX.2-klein-4B, 4-bit, 4 steps: about 11 s at 512×512 on an M3 Pro 18 GB. At 1024², expect roughly 30–45 s on an M-Pro and 10–20 s on an M-Max.
- Z-Image-Turbo, 4-bit, 9 steps: about 12 s reported on a high-end chip. Expect 20–60 s on an M-Pro.
- Qwen-Image, 8-bit: about 8.5 s/step, so roughly 3 min for 20 steps.

UX target: under 60 s, with progress streamed per denoising step.

### Species fidelity techniques (coordinate with the training-data and composition research)

- **Per-species LoRAs** (mflux supports multi-LoRA and training) for flowers base models render poorly (e.g. *Asphodel*, *Zinnia elegans* cultivars, *Lathyrus* vs. *Pisum*).
- **Reference-image conditioning** with FLUX.2 klein's multi-reference edit, using KB-stored reference photos.
- **ControlNet / layout:** a bouquet layout sketch or depth map from a template (round posy, cascade, tussie-mussie) to keep composition consistent.
- **Regional prompting** (ComfyUI) when 5+ species merge into each other.

---

## 4. Knowledge base

**SQLite as the source of truth**: one file, zero ops, version-controllable seed data, and FTS5 built in. Move to Postgres + pgvector only when hosted with concurrent writers.

### Schema (core)

```sql
species(id, scientific_name, common_names_json, family, visual_descriptor, reference_images_json, lora_id NULL)
variant(id, species_id, colour, form, visual_descriptor)          -- e.g. rose/red, rose/yellow, carnation/striped
source(id, author, title, year, publisher, place, url, archive_id, notes)   -- e.g. Kate Greenaway 1884, Henrietta Dumont 1851
meaning(id, species_id, variant_id NULL, text, normalized_text, sentiment, tags_json)
meaning_citation(meaning_id, source_id, page, quoted_text)        -- many sources per meaning
meaning_fts USING fts5(text, normalized_text, tags)
meaning_vec USING vec0(meaning_id INTEGER PRIMARY KEY, embedding float[768])  -- sqlite-vec
kb_meta(key, value)  -- kb_version, embed_model
```

- Meanings vary across sources (e.g. different books give different meanings for the same flower). Keep **every citation** and show "attested in N sources" in the legend. Allow a `conflicts_with` note.
- The *data* lives in versioned **YAML/CSV under `kb/data/`** (written by the historical-sources research), and `scripts/build_kb.py` compiles it into `data/flowers.db`, including embeddings. That keeps the KB diffable and reviewable.

### Vector index choice

| Option | Verdict |
|---|---|
| **sqlite-vec** | **Recommended.** It's a loadable SQLite extension (`pip install sqlite-vec`), so vectors live in the same DB file. It's still pre-v1 (stable 0.1.9, March 2026) ([repo](https://github.com/asg017/sqlite-vec)), but brute-force KNN over a few thousand vectors is instant. Don't confuse it with `sqliteai-vector`, which is Elastic-licensed. |
| LanceDB | Good embedded option, but a second storage system. |
| Chroma | Heavier; a separate persistence layer. Unnecessary at this scale. |

Use hybrid retrieval: vector KNN (top 30) + FTS5 (top 30) → reciprocal-rank fusion → about 30 candidates to the LLM. At this scale you could even send **the entire meanings list** (~1–2k short lines) to a 32k-context model and skip retrieval, which is a useful baseline to evaluate against.

---

## 5. Backend and frontend stack

### Backend: Python 3.12 + FastAPI

- The ML ecosystem (mflux, diffusers, the Ollama client, sqlite-vec) is Python, so a single language is simplest.
- Stack: `fastapi`, `uvicorn`, `pydantic` v2 (shared schemas, including the LLM's JSON schema), `sse-starlette`, `httpx` (Ollama/ComfyUI clients), `sqlite-vec`, `jinja2`. Use `uv` for env and lockfile.
- The image worker runs in the same process for v1 (mflux in-process). Split it into its own process (`services/image` as a small FastAPI app) once you use ComfyUI or move hosting.

### Frontend options

| Option | Fit |
|---|---|
| **Jinja templates + HTMX (+ htmx SSE extension) + a little CSS** | **Recommended for v1.** No build step, one language, server-rendered result pages that are shareable by URL. The UI is small: one form and one result page. |
| SvelteKit | Best choice if the UI grows (interactive bouquet editing, swapping flowers, galleries). Small bundles and good DX. A reasonable v2 move, with the FastAPI JSON API unchanged. |
| Next.js | Overkill. It adds a Node server and React complexity with no benefit here. |

Keep the backend **API-first** (`/api/...` JSON endpoints), with HTML routes as a thin layer, so a SvelteKit frontend can replace the templates later.

### Result page design

```
┌───────────────────────────────────────────────────────────────┐
│  "I'm sorry, and I still love you."                           │
│ ┌───────────────────────────┐  ┌────────────────────────────┐ │
│ │                           │  │ ① Purple Hyacinth          │ │
│ │     [ bouquet image ]     │  │   "Sorrow; please forgive" │ │
│ │  numbered hover hotspots  │  │   Why: …one sentence…      │ │
│ │                           │  │   Source: Greenaway, 1884, │ │
│ └───────────────────────────┘  │   p.23 ▸ quote             │ │
│  [Regenerate] [Download] [Share]│ ② Red Rose  "Love" …       │ │
│                                 └────────────────────────────┘ │
│  ▸ About these sources / how meanings vary between books      │
└───────────────────────────────────────────────────────────────┘
```

- The legend renders before the image (it comes from the KB), so the page feels responsive.
- Each legend card shows common and scientific name, colour variant, meaning, the LLM's "why", and **expandable citations** (author, title, year, page, quote, link to a scanned edition such as the Internet Archive or BHL).
- Victorian styling: serif type, botanical-plate feel, a small reference thumbnail of the real species next to each entry (helps users spot AI inaccuracies).
- Include a "this image is AI-generated; flower appearance may be imperfect" note.

---

## 6. Path to later hosting: swappable providers

Define three narrow interfaces in `app/providers/` and pick implementations by config (`settings.toml` / env):

```python
class LLMProvider(Protocol):
    async def select_flowers(self, message: str, candidates: list[Candidate]) -> Selection: ...
    # impls: OllamaLLM, OpenAICompatLLM(base_url, model)  ← covers LM Studio, llama-server, vLLM, hosted APIs

class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
    # impls: OllamaEmbedder, SentenceTransformersEmbedder, HostedEmbedder

class ImageGenerator(Protocol):
    async def generate(self, req: ImageRequest, on_progress: Callable[[Progress], None]) -> ImageResult: ...
    # impls: MfluxGenerator (in-proc), ComfyUIGenerator(url, workflow_json), FakeImageGenerator (dev/tests),
    #        later: HostedGenerator (Replicate/fal/Modal/own GPU box running ComfyUI)
```

- `ImageRequest` is model-agnostic (prompt parts per flower, layout template, seed, size, LoRAs by **logical** id). Each adapter maps those to its own params and workflow JSON.
- `Selection` is the Pydantic model whose `model_json_schema()` is sent to the LLM. Hosted APIs that support JSON-schema output take the same schema.
- Storage is behind a `BlobStore` (local dir → S3/R2) and the DB URL (SQLite → Postgres + pgvector).
- Queue: in-process worker → arq/Redis or a GPU worker service. The SSE contract to the browser stays the same.
- Hosting the **ComfyUI adapter on a CUDA box** is the most portable path, because the same workflow JSON runs unchanged.

---

## 7. Repo layout

```
language-of-flowers/
├── research/                      # research notes (this file, sources, training data…)
├── kb/
│   ├── data/                      # species.yaml, variants.yaml, sources.yaml, meanings.csv (human-edited)
│   ├── reference_images/          # licensed species photos (for UI + conditioning)
│   └── schema.sql
├── app/
│   ├── main.py                    # FastAPI app, lifespan starts worker
│   ├── config.py                  # pydantic-settings: provider choices, model ids, paths
│   ├── api/                       # routes: bouquets.py (POST, GET, SSE), health.py
│   ├── web/templates/, web/static/  # Jinja + HTMX + CSS
│   ├── domain/                    # schemas.py (Selection, ImageRequest…), selection.py, validation.py, prompt_builder.py
│   ├── kb/                        # repository.py (SQLite access), retrieval.py (vec + FTS hybrid)
│   ├── providers/
│   │   ├── llm/ (base.py, ollama.py, openai_compat.py)
│   │   ├── embed/ (ollama.py)
│   │   └── image/ (base.py, mflux_gen.py, comfyui.py, fake.py, workflows/*.json)
│   ├── jobs/                      # queue.py (SQLite job table + asyncio worker), events.py (SSE pub/sub)
│   └── storage/                   # blobstore.py, cache.py
├── scripts/
│   ├── build_kb.py                # YAML/CSV → data/flowers.db + embeddings
│   ├── bench_image.py             # speed/memory benchmark per model/quant/resolution
│   └── eval_selection.py          # runs a fixed set of messages, checks picks/citations
├── tests/                         # unit (validation, prompt builder), integration with Fake providers
├── data/                          # (gitignored) flowers.db, renders/, model cache
├── pyproject.toml / uv.lock
└── Makefile                       # make kb, make dev, make bench
```

---

## 8. v1 milestone plan

| # | Milestone | Done when |
|---|---|---|
| **M0** | Hardware decision + benchmark (about 1 day) | An Apple Silicon target is chosen; `bench_image.py` reports seconds/image and peak memory for Z-Image-Turbo and FLUX.2-klein-4B at 768² and 1024² (4/8-bit); the default model is picked. |
| **M1** | Knowledge base | `build_kb.py` loads around 100 species / 300 meanings with citations from the sources research. FTS + sqlite-vec retrieval returns sensible candidates for 20 test emotions. |
| **M2** | Selection service | Ollama + Qwen3.5 (size by RAM) returns schema-valid `Selection` from candidates. Validation and retry work. `eval_selection.py` passes on a 30–50 message golden set (no invented ids, sensible picks, no contradictory meanings). Runs on the Intel dev Mac. |
| **M3** | Web app skeleton | FastAPI + HTMX form → result page with the legend and citations, using `FakeImageGenerator`. SSE progress works end-to-end. Runs on the Intel dev Mac. |
| **M4** | Image generation | `MfluxGenerator` + `PromptBuilder` with per-species visual descriptors and 2–3 layout templates. Job queue, render cache, regenerate-with-new-seed. |
| **M5** | Fidelity pass | Identify the 10–20 species the base model gets wrong; add reference conditioning and/or LoRAs (per the training-data research); optional ComfyUI regional-prompting workflow. |
| **M6** | Polish and packaging | Victorian styling, download/share, an "about the sources" page, `make dev` one-command start (checks that Ollama is running and models are pulled), README. Licences recorded for all weights and images. |

---

## 9. Minimum hardware requirements

| Tier | Machine | Experience |
|---|---|---|
| **Dev only** | Intel Mac 16 GB (the current machine) | Web app, KB, and LLM (CPU, ~9B Q4, slow but usable for selection). **No practical image generation**; use the Fake generator or a remote local GPU box. |
| **Minimum runtime** | Apple Silicon M1/M2 **16 GB** | 9B-class LLM + Z-Image-Turbo/FLUX.2-klein-4B at 4-bit, **one at a time** (unload the LLM before rendering). Roughly 45–90 s per bouquet at 768–1024². |
| **Recommended** | Apple Silicon **M2/M3/M4 Pro, 32 GB** | 35B-A3B MoE LLM + 8-bit image model with swapping. Roughly 20–45 s per bouquet. |
| **Comfortable** | M-Max/Ultra **64 GB+** | Everything resident; Qwen-Image possible; fastest iteration and LoRA training. |

Disk: about 30–60 GB for models (LLM 5–20 GB, image model 3–15 GB per quant, plus embeddings and LoRAs).

---

## Summary of recommendations

- **Stack:** FastAPI (Python 3.12, uv) + Jinja/HTMX + SSE; SQLite + FTS5 + sqlite-vec KB built from versioned YAML/CSV; in-process asyncio job worker with a SQLite job table.
- **LLM:** Ollama with JSON-schema `format`. Qwen3.5-9B (16 GB), Qwen3.5-35B-A3B or Gemma 4 26B MoE (32 GB), or Qwen3.5-27B / Gemma 4 31B (64 GB). All Apache 2.0. The LLM only selects from retrieved KB ids, so citations are always real.
- **Image:** mflux in-process with **Z-Image-Turbo** (Apache 2.0) as the default and **FLUX.2-klein-4B** (Apache 2.0) as the alternative. ComfyUI API adapter for regional prompting and CUDA hosting later. Avoid FLUX dev/klein-9B (non-commercial).
- **Portability:** `LLMProvider` / `Embedder` / `ImageGenerator` / `BlobStore` interfaces. OpenAI-compatible LLM adapter and ComfyUI workflow JSON make a later hosted move mostly a config change.
- **Hardware caveat:** the current machine is an Intel Mac. It can develop everything except image rendering, so v1 runtime needs Apple Silicon (32 GB recommended) or a LAN GPU box.

## Sources

- Ollama structured outputs: https://docs.ollama.com/capabilities/structured-outputs
- Ollama MLX preview (Mar 2026): https://ollama.com/blog ; https://thenewstack.io/ollama-taps-apples-mlx/
- Ollama macOS (Intel = CPU only): https://docs.ollama.com/macos
- mflux repo (models, LoRA, ControlNet, Python API): https://github.com/filipstrand/mflux
- FLUX.2 klein licences: https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence ; https://huggingface.co/black-forest-labs/FLUX.2-klein-base-4B
- Z-Image-Turbo (Apache 2.0): https://huggingface.co/Tongyi-MAI/Z-Image-Turbo
- Community speed figures: https://huggingface.co/ar9av/FLUX.2-klein-4B-mflux-4bit ; https://huggingface.co/mlx-community/Qwen-Image-2512-8bit
- Qwen3.5 family (Apache 2.0): https://www.alibabagroup.com/document-1960233590314762240 ; https://simonwillison.net/2026/Feb/17/qwen35/
- Gemma 4 (Apr 2026, Apache 2.0): https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/
- ComfyUI server routes / websocket: https://docs.comfy.org/development/comfyui-server/comms_routes
- ComfyUI Desktop requirements (Apple Silicon): https://docs.comfy.org/installation/desktop/macos
- PyTorch macOS x86 deprecation: https://dev-discuss.pytorch.org/t/pytorch-macos-x86-builds-deprecation-starting-january-2024/1690
- sqlite-vec: https://github.com/asg017/sqlite-vec
- Draw Things HTTP API (community): https://gist.github.com/xeoncross/a84b2ebcf48f13d4f9cb2f87fba0407b
