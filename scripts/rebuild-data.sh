#!/usr/bin/env bash
# Rebuild everything in the gitignored data/ folder from committed files plus public downloads,
# then rebuild the meanings knowledge base. Safe to re-run: finished steps are skipped.
# See DATA.md for what each step does and what needs a human.
#
#   scripts/rebuild-data.sh            # meanings pipeline
#   scripts/rebuild-data.sh --ocr      # also re-download the catalogue OCR texts (data/ocr/)
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"

ELLIOTT=data/sources/elliott-2013-victorian-language-of-flowers.pdf
ELLIOTT_URL="http://web.archive.org/web/20250828160034id_/https://www.rhs.org.uk/about-us/pdfs/publications/lindley-library-occasional-papers/volume-ten.pdf"

step() { printf '\n== %s\n' "$*"; }

step "Python environment"
uv sync --all-groups

step "Elliott 2013 (in copyright: local only, used as an index)"
mkdir -p data/sources data/derived
if [ ! -s "$ELLIOTT" ]; then
  curl -fL --retry 3 -o "$ELLIOTT" "$ELLIOTT_URL"
fi
[ -s data/derived/elliott_table2.csv ] ||
  uv run python -I tools/extract_elliott_table2.py "$ELLIOTT" data/derived/elliott_table2.csv

step "Common plant names from Wikidata"
[ -s data/derived/wikidata_names.csv ] || uv run python tools/fetch_wikidata_names.py

step "Texts of the 19th-century sources (Internet Archive, Gutenberg, Wayback, hand-downloaded PDFs)"
uv run python tools/fetch_source_texts.py

step "Verify Elliott's claims against the originals"
uv run python tools/verify_meanings.py

step "Build the knowledge base"
uv run python kb/build.py                                              # local: + Elliott ids, unverified claims
uv run python kb/build.py --verified-only --db data/kb-verified.sqlite # committed data only
uv run pytest -q
if curl -sf http://localhost:11434/api/tags >/dev/null; then
  uv run python -m app.kb.index        # app search index (needs Ollama + bge-m3; embeddings are cached)
else
  echo "Ollama is not running: skipped the app search index (uv run python -m app.kb.index)"
fi

step "Review batches for Claude Desktop (local; they quote Elliott)"
uv run python tools/make_meaning_review.py

if [ "${1:-}" = "--ocr" ]; then
  step "Catalogue OCR texts (data/ocr/)"
  uv run python tools/download_ocr.py
fi

step "Done"
if git diff --quiet -- kb/data; then
  echo "kb/data/ is unchanged: the rebuild reproduced the committed verification."
else
  echo "kb/data/ changed (git diff kb/data). Expected if inputs changed; otherwise investigate before committing."
fi
