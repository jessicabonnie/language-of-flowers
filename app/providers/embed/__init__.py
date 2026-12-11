"""Embedding providers."""
from app.config import Settings


def make_embedder(settings: Settings, cached: bool = True):
    """The configured embedder ('hashing' for tests, otherwise an Ollama model name)."""
    if settings.embed_model.startswith("hashing"):
        from app.providers.embed.hashing import HashingEmbedder
        return HashingEmbedder()
    from app.providers.embed.ollama import OllamaEmbedder
    emb = OllamaEmbedder(settings.embed_model, settings.ollama_url)
    if cached:
        from app.providers.embed.cache import CachedEmbedder
        emb = CachedEmbedder(emb, settings.embed_cache)
    return emb
