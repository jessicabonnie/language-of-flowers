# language-of-flowers

App to translate complex messages into bouquets, and to translate what a bouquet tells you, using the historical "language of flowers" (floriography).

- **Catalogue**: digitized 19th-century floriography books, periodicals and ephemera, in `research/`.
- **Bouquet app** (planned): enter a message, get a realistic bouquet of flowers whose historical meanings convey it, plus a cited explanation of each flower. v1 runs fully locally.

## Setup (macOS)

```sh
git clone git@github.com:jessicabonnie/language-of-flowers.git
cd language-of-flowers
scripts/setup-mac.sh          # add --no-models to skip the LLM download
```

The script detects Apple Silicon vs. Intel and the amount of RAM:
- **Apple Silicon** (recommended): installs the MLX extras (`mlx`, `mlx-lm`, `mflux`) and pulls an Ollama MLX build of a Qwen3.5 model sized to the RAM.
- **Intel**: installs everything except image generation.

## Useful commands

```sh
uv run python tools/check_links.py research/*.md > research/link-check.tsv   # verify catalogue links
```

See `CLAUDE.md` for project conventions and `research/app-architecture.md` for the app plan.
