"""Scripted LLM for tests: returns queued replies per schema name. A reply is a dict, a raw
string, or a function (system, user) -> dict | str, for replies that depend on the prompt."""
import json
from collections import defaultdict, deque

from app.providers.llm.base import LLMError, T


class ScriptedLLM:
    model_id = "scripted"

    def __init__(self, replies: dict[str, list]):
        self.replies = defaultdict(deque, {k: deque(v) for k, v in replies.items()})
        self.calls: list[tuple[str, str, str]] = []

    def complete_json(self, system: str, user: str, schema: type[T]) -> T:
        self.calls.append((schema.__name__, system, user))
        reply = self.replies[schema.__name__].popleft()
        if callable(reply):
            reply = reply(system, user)
        raw = reply if isinstance(reply, str) else json.dumps(reply)
        try:
            return schema.model_validate_json(raw)
        except Exception as e:
            raise LLMError(str(e), raw) from e
