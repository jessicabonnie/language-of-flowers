"""LLM providers."""
from app.config import Settings


def make_llm(settings: Settings):
    from app.providers.llm.ollama import OllamaLLM
    return OllamaLLM(settings.llm_model, settings.ollama_url)
