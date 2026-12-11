# M0: image-model benchmark and decision

**Status:** the harness is ready (`scripts/bench_image.py`); the benchmark itself has **not been run yet**. It needs the Apple Silicon Mac, because the Intel dev Mac can't run MLX.

## What M0 decides
1. **The default image model for v1**, and the size and quantization to render at.
2. **The open licensing question** from `CLAUDE.md`:
   - `research/app-architecture.md` recommends Z-Image-Turbo or FLUX.2-klein-4B, both Apache-2.0.
   - `research/bouquet-composition.md` recommends FLUX 3 Image Klein, under the FLUX Kommunity License: free commercial use ends at US$5M revenue, and the licence must be accepted on Hugging Face. Its fallback, Qwen-Image-2.1, is research-only.

## Candidates (mflux 0.24 supports all four)

| id in the script | mflux command | default steps | licence | in default run |
|---|---|---|---|---|
| `z-image-turbo` | `mflux-generate-z-image-turbo` | 9 | Apache-2.0 | yes |
| `flux2-klein-4b` | `mflux-generate-flux2 --model flux2-klein-4b` | 4 | Apache-2.0 | yes |
| `flux3-image-klein` | `mflux-generate-flux3` | 16 | FLUX Kommunity v1.0 | only if named |
| `qwen-image-2.1-turbo` | `mflux-generate-qwen-2 --model qwen-image-2.1-turbo` | model default | research-only | only if named |

**Avoid:** FLUX.1-dev and FLUX.2-klein-9B, which are non-commercial.

## Procedure (on the Apple Silicon Mac)

```sh
scripts/setup-mac.sh                                   # installs the apple extra (mlx, mflux)
uv run python scripts/bench_image.py --dry-run         # check the commands
uv run python scripts/bench_image.py                   # the two Apache-2.0 models: 768 and 1024, q4 and q8
# optional, for the licensing comparison (accept the licence on Hugging Face and `hf auth login` first):
uv run python scripts/bench_image.py --models flux3-image-klein --sizes 1024 --quant 8
```

- Each image runs one mflux command under `/usr/bin/time -l`. The time includes loading the model; the app's in-process adapter (M4) loads it once.
- A model's first run also downloads its weights, so it is marked `first` and left out of the summary.
- Results go to `data/bench/<date>-<chip>-<RAM>/`: `results.csv`, plus every image.
- On 16 GB, stop Ollama first (`ollama stop <model>`) so the image model has the memory.

## Decision criteria
1. **Licence fits sharing the app later.** This is a hard requirement unless we decide otherwise. FLUX 3 Klein is acceptable only if we accept the US$5M cap and the click-through licence.
2. **Species fidelity.** Judge the images by eye against reference photos. Does each prompt's species read correctly?
   - lily of the valley, not snowdrop;
   - sweet violet, not pansy;
   - carnation, not rose;
   - myrtle and rosemary distinguishable;
   - forget-me-not with five petals and a yellow eye.
   This matters most, because the app's meanings are species-specific.
3. **Speed:** under about 30 s per image at the chosen size, so the result page doesn't stall. The legend shows first either way.
4. **Peak memory** leaves room for the LLM on 32 GB, or allows taking turns with it on 16 GB.

## Results

*To fill in after the run:* paste the script's summary table here, with a fidelity score (0–2) per prompt and model, and record the decision in `CLAUDE.md`.
