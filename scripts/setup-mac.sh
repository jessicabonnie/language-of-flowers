#!/usr/bin/env bash
# Set up a Mac for developing the language-of-flowers app.
# Detects Apple Silicon vs Intel and memory, installs uv + Python deps,
# installs Ollama and pulls an LLM sized to this machine.
#
# Usage: scripts/setup-mac.sh [--no-models]
set -euo pipefail
cd "$(dirname "$0")/.."

PULL_MODELS=1
[[ "${1:-}" == "--no-models" ]] && PULL_MODELS=0

ARCH=$(uname -m)
MEM_GB=$(( $(sysctl -n hw.memsize) / 1024 / 1024 / 1024 ))
CHIP=$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)
echo "Machine: $CHIP ($ARCH), ${MEM_GB} GB RAM"

if ! command -v brew >/dev/null; then
  echo "Homebrew is required: https://brew.sh" >&2; exit 1
fi
if ! command -v uv >/dev/null; then
  # Homebrew no longer supports Intel Macs; fall back to a private venv for uv.
  brew install uv 2>/dev/null || {
    python3 -m venv "$HOME/.local/share/uv-tool"
    "$HOME/.local/share/uv-tool/bin/pip" install -q uv
    mkdir -p "$HOME/.local/bin" && ln -sf "$HOME/.local/share/uv-tool/bin/uv" "$HOME/.local/bin/uv"
    export PATH="$HOME/.local/bin:$PATH"
  }
fi

if [[ "$ARCH" == "arm64" ]]; then
  echo "Apple Silicon: installing MLX extras (mlx, mlx-lm, mflux)"
  uv sync --extra apple --all-groups
else
  echo "Intel Mac: skipping MLX extras. Image generation is not supported here;"
  echo "use the fake image generator for development."
  uv sync --all-groups
fi

command -v ollama >/dev/null || brew install ollama
if ! curl -sf http://localhost:11434/api/version >/dev/null; then
  echo "Starting Ollama service"
  brew services start ollama
  for _ in $(seq 1 20); do curl -sf http://localhost:11434/api/version >/dev/null && break; sleep 1; done
fi

if (( PULL_MODELS )); then
  # Sizes follow research/app-architecture.md. On Apple Silicon prefer
  # Ollama's MLX builds (-mlx tags), falling back to the default GGUF build.
  if   (( MEM_GB >= 64 )); then LLM=qwen3.5:27b
  elif (( MEM_GB >= 32 )); then LLM=qwen3.5:35b
  else                          LLM=qwen3.5:9b
  fi
  if [[ "$ARCH" == "arm64" ]]; then
    ollama pull "${LLM}-mlx" || ollama pull "$LLM"
  else
    ollama pull "$LLM"
  fi
  ollama pull bge-m3            # multilingual embedder for retrieval (MIT)
fi

cat <<EOF

Done.
  Python env : .venv (run things with: uv run python ...)
  LLM        : ${LLM:-skipped}  (Ollama at http://localhost:11434)
EOF
if [[ "$ARCH" == "arm64" ]]; then
  if (( MEM_GB < 32 )); then
    echo "  Note: ${MEM_GB} GB RAM, so run the LLM and image model one at a time (Ollama keep_alive: 0)."
  fi
  echo "  Image models (Z-Image-Turbo / FLUX.2-klein-4B) download from Hugging Face on first use via mflux."
fi
