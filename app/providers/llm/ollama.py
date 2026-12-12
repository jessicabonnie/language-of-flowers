"""LLM via a local Ollama server (POST /api/chat with a JSON-schema `format`)."""
import httpx
from pydantic import ValidationError

from app.providers.llm.base import LLMError, T


class OllamaLLM:
    def __init__(self, model: str, url: str = "http://localhost:11434", temperature: float = 0.2,
                 num_ctx: int = 4096, keep_alive: str | int = "10m", timeout: float = 600):
        self.model, self.url = model, url.rstrip("/")
        self.model_id = f"ollama:{model}"
        self.options = {"temperature": temperature, "num_ctx": num_ctx}
        self.keep_alive = keep_alive  # 0 unloads after each call (16 GB Macs, before rendering)
        self.client = httpx.Client(timeout=timeout)

    def complete_json(self, system: str, user: str, schema: type[T]) -> T:
        body = {"model": self.model, "stream": False, "format": schema.model_json_schema(),
                "options": self.options, "keep_alive": self.keep_alive,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if self.model.startswith("qwen3"):
            body["think"] = False  # reasoning traces add minutes on CPU and aren't needed here
        r = self.client.post(f"{self.url}/api/chat", json=body)
        if r.status_code == 404:
            raise RuntimeError(f"Ollama has no model {self.model!r}: run `ollama pull {self.model}`")
        r.raise_for_status()
        raw = r.json()["message"]["content"]
        try:
            return schema.model_validate_json(raw)
        except ValidationError as e:
            raise LLMError(f"reply does not match {schema.__name__}: {e.errors()[:3]}", raw) from e
