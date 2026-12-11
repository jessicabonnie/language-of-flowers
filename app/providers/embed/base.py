"""Embedder interface: text in, vectors out. Implementations: Ollama (local), hashing (tests)."""
from typing import Protocol


class Embedder(Protocol):
    #: identifies the vector space; stored with the index so a mismatch is caught
    model_id: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...
