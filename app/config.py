"""App settings, read from environment variables (prefix LOF_) with local-first defaults.

Model backends are chosen here so hosted options can be swapped in later without code changes.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env(name, default):
    return os.environ.get(f"LOF_{name}", default)


@dataclass(frozen=True)
class Settings:
    # Knowledge base built by kb/build.py. The app only ever shows meanings verified against the
    # original books (meaning.verified_original = 1); see app/kb/index.py.
    kb_db: Path = field(default_factory=lambda: Path(_env("KB_DB", ROOT / "data/kb.sqlite")))
    ollama_url: str = field(default_factory=lambda: _env("OLLAMA_URL", "http://localhost:11434"))
    # Multilingual, so the French sources (La Tour, Delachénaye) are searchable too. MIT licence.
    embed_model: str = field(default_factory=lambda: _env("EMBED_MODEL", "bge-m3"))
    embed_cache: Path = field(default_factory=lambda: Path(_env("EMBED_CACHE", ROOT / "data/embed-cache.sqlite")))
    # Selection LLM. qwen3.5 sized to RAM is the target (scripts/setup-mac.sh); mistral is what an
    # old Ollama (< the version qwen3.5 needs) can run.
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "qwen3.5:9b"))
    # Image backend: "fake" (any Mac, for development) or "mflux" (Apple Silicon, from M4).
    image_generator: str = field(default_factory=lambda: _env("IMAGE_GENERATOR", "fake"))
    renders_dir: Path = field(default_factory=lambda: Path(_env("RENDERS_DIR", ROOT / "data/renders")))


def get_settings() -> Settings:
    return Settings()
