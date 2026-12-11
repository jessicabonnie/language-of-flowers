"""Embeddings from a local Ollama server (POST /api/embed)."""
import httpx


class OllamaEmbedder:
    def __init__(self, model: str = "bge-m3", url: str = "http://localhost:11434", batch: int = 64,
                 timeout: float = 300):
        self.model, self.url, self.batch = model, url.rstrip("/"), batch
        self.model_id = f"ollama:{model}"
        self.client = httpx.Client(timeout=timeout)

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch):
            r = self.client.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts[i:i + self.batch]})
            if r.status_code == 404:
                raise RuntimeError(f"Ollama has no model {self.model!r}: run `ollama pull {self.model}`")
            r.raise_for_status()
            out.extend(r.json()["embeddings"])
        return out
