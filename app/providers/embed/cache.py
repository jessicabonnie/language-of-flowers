"""On-disk cache around any Embedder, keyed by (model_id, text).

kb/build.py recreates the knowledge base from scratch, so without this every rebuild would
re-embed every meaning (minutes on a CPU-only Mac).
"""
import sqlite3
import struct
from pathlib import Path


class CachedEmbedder:
    def __init__(self, inner, path: Path):
        self.inner, self.model_id = inner, inner.model_id
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS embedding (model TEXT, text TEXT, vec BLOB, PRIMARY KEY (model, text))")

    def embed(self, texts: list[str]) -> list[list[float]]:
        found = {}
        for i in range(0, len(texts), 500):
            chunk = texts[i:i + 500]
            q = f"SELECT text, vec FROM embedding WHERE model=? AND text IN ({','.join('?' * len(chunk))})"
            for text, blob in self.db.execute(q, [self.model_id, *chunk]):
                found[text] = list(struct.unpack(f"{len(blob) // 4}f", blob))
        missing = list(dict.fromkeys(t for t in texts if t not in found))
        if missing:
            for text, vec in zip(missing, self.inner.embed(missing), strict=True):
                found[text] = vec
                self.db.execute("INSERT OR REPLACE INTO embedding VALUES (?,?,?)",
                                (self.model_id, text, struct.pack(f"{len(vec)}f", *vec)))
            self.db.commit()
        return [found[t] for t in texts]
