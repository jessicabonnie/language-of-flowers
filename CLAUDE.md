# Language of Flowers — project context for Claude

## What this project is
Two strands:
1. **Historical catalogue**: older (mostly 19th-century) "language of flowers" (floriography) books, periodicals, ephemera and related plant-lore that are freely available online, with links to each digitized edition.
2. **Bouquet app**: a user enters a message or emotion on a website. The app picks flowers whose *historical* meanings convey it, renders a realistic bouquet of those specific species with a local image model, and explains each flower with citations to the historical sources.

**v1 runs entirely locally**: no hosted model APIs. Keep model backends behind small interfaces (`LLMProvider`, `Embedder`, `ImageGenerator`, `BlobStore`) so hosted options can be swapped in later.

## Hardware
- **Target dev machine: Apple Silicon Mac.** Prefer MLX-native tooling: `mflux` for image generation, Ollama `-mlx` model tags or `mlx-lm` for the LLM. Use PyTorch/MPS only when a tool has no MLX path. Check memory with `sysctl -n hw.memsize` and size models to it (table in `research/app-architecture.md` §LLM):
  - **16 GB:** run the LLM and the image model one at a time. Unload the LLM before rendering (Ollama `keep_alive: 0`).
  - **32 GB:** recommended.
  - **64 GB+:** both models can stay loaded.
- The original machine was a 2019 **Intel** MacBook Pro (16 GB). There, MLX, mflux and current PyTorch don't work and Ollama is CPU-only. On Intel, work on the web app, knowledge base and LLM selection with a fake image generator, and don't attempt image generation.
- Run `scripts/setup-mac.sh` on a new machine. It detects the chip and RAM, installs the matching extras and pulls a matching LLM.

## Model licensing (the app may be shared later)
- **Use (Apache 2.0):** Z-Image-Turbo (default image model), FLUX.2-klein-4B, the Qwen3.5 family, Gemma 4.
- **Avoid:** FLUX.1-dev and FLUX.2-klein-9B. Both are non-commercial.
- **Open decision:** `research/bouquet-composition.md` instead proposes FLUX 3 Image Klein, whose free commercial use ends at $5M revenue, with Qwen-Image-2.1 as the fallback. Qwen-Image-2.1 is research-only. Settle this in milestone M0 by benchmarking against `research/app-architecture.md`'s picks.
- Record the licence of any image data used for fine-tuning. iNaturalist photos carry per-photo licences, and CC-BY-NC is common there.

## Repo layout
- `research/`: agent research reports (markdown). Each records its sources and which links were verified.
  - `american-books.md`, `british-books.md`, `origins-and-continental.md`, `ephemera-periodicals-and-bibliographies.md`: catalogue inputs.
  - `image-data-sources.md`, `bouquet-composition.md`, `app-architecture.md`: app design research.
  - `manual-link-check-prompt.md`: a prompt for Claude Desktop (browser) to verify links on sites that block scripts.
- `tools/check_links.py`: verifies every URL in the given markdown files. Run it with `uv run python tools/check_links.py research/*.md`.
  - Internet Archive and HathiTrust are checked through their official metadata APIs.
  - The Biodiversity Heritage Library (BHL) is Cloudflare-blocked, so its links are reported as `NEEDS_BROWSER`.
  - Results go in `research/link-check.tsv`.
- `tools/make_browser_prompt.py`: regenerates `research/manual-link-check-prompt.md` from `link-check.tsv`, listing every unverified link with its context, grouped by site.
- `kb/`: the meanings knowledge base: schema, seeds, `build.py` and `interpret.py`, which reads whole bouquets, including combinations, arrangements and presentation grammar. See `kb/README.md`.
  - Elliott 2013 Table 2 is extracted by `tools/extract_elliott_table2.py` into `data/derived/` (in copyright, so never commit it).
- `app/`: the bouquet app; status, layout and results are in `app/README.md`. The milestones (M0–M6) are in `research/app-architecture.md`. The KB is built by `kb/build.py` (in place of the plan's `scripts/build_kb.py`) and indexed for search by `python -m app.kb.index`.

## Conventions
- **Catalogue merging:** translations and adaptations are separate entries, linked to their original (e.g. Shoberl's English *Language of Flowers* ↔ Charlotte de la Tour's *Le Langage des fleurs*). Merge only true duplicates (the same edition found by different agents). Every entry records its language.
- **Meanings data:** flower meanings vary between sources, eras and languages. Store every meaning with its citation (work, edition, year, language), and never collapse them into one "true" meaning. The LLM may only select from knowledge-base ids, so every citation shown to users is real.
- **Link status:** mark links that haven't been checked as *unverified*. Don't work around bot protection (Cloudflare challenges, CAPTCHAs). Hand those links to a human or a browser session instead.
- **Python:** managed with `uv`, Python 3.12 (see `.python-version`). Run scripts that read downloaded or untrusted files with `python -I`.
- **Copyright:** the repo is public on GitHub. Never commit in-copyright material (e.g. Elliott 2013, or extractions from it); keep it in `data/`.
- **Downloaded scans and OCR text** go in `data/` (gitignored). Model weights stay in the Hugging Face and Ollama caches, never in the repo.

## Status (2026-12-11)
- **Picking up the data work:** read `DATA.md`. It covers rebuilding `data/` on a new machine (`scripts/rebuild-data.sh`), what is committed and what is local, and the open data work in priority order.
- **Catalogue:** `research/catalogue.yaml` (source of truth, 392 works) is rendered to `research/catalogue.md` by `tools/render_catalogue.py`. The Claude Desktop browser check is merged in (`tools/merge_link_check.py`), and its unmatched finds were sorted by `tools/sort_link_check_finds.py`, with each decision in `research/link-check-sorting.md`. Six finds are left for a browser or are out of scope: see that file.
- **Meanings knowledge base:** 4,291 of 4,871 meaning claims are verified against the original 19th-century scans and committed in `kb/data/meanings_verified.csv`. It also has 5 combination and arrangement emblems and 23 grammar rules. Elliott 2013 is used only locally, as an index. Next steps are in `kb/README.md` under "Not done yet".
- The remaining 580 unverified claims can be checked later with Claude Desktop (`tools/make_meaning_review.py`). The app can start now on the verified data.
- **App:** M1 (retrieval) is done. The M0 benchmark harness is ready, but it must be run on the Apple Silicon Mac (`research/m0-image-benchmark.md`); that run settles the image-model licensing decision. M2 (selection) code is done and tested with a scripted LLM. Its real-model evaluation is pending: it needs an Ollama update for `qwen3.5:9b`, and enough free memory (see `app/README.md`). M3 (web skeleton with the fake image generator) can start meanwhile.
- **Embedder:** `bge-m3` via Ollama (multilingual, MIT), so the French meanings are searchable.
