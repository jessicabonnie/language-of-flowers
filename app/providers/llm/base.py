"""LLMProvider interface: a system and user prompt in, an instance of a Pydantic schema out.

The schema's JSON Schema is sent to the model as its required output format (Ollama
`format`, or `response_format` on OpenAI-compatible and hosted APIs), so one interface
covers local and hosted backends."""
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """The model's reply was not valid JSON for the schema. `raw` holds the reply."""

    def __init__(self, message: str, raw: str = ""):
        super().__init__(message)
        self.raw = raw


class LLMProvider(Protocol):
    model_id: str

    def complete_json(self, system: str, user: str, schema: type[T]) -> T: ...
