"""Deterministic bag-of-words embedder for tests: no model, no network.

Similar wording gives similar vectors; it knows nothing about synonyms, so it is only a
stand-in for exercising the index and retrieval code.
"""
import hashlib
import math
import re


class HashingEmbedder:
    def __init__(self, dim: int = 256):
        self.dim = dim
        self.model_id = f"hashing:{dim}"

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for word in re.findall(r"\w{3,}", text.lower()):
            h = int.from_bytes(hashlib.md5(word[:6].encode()).digest()[:4], "little")
            v[h % self.dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]
