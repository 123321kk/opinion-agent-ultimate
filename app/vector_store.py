from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Iterable, List

from .schemas import EvidenceRecord
from .utils import cosine_similarity, hashed_vector, load_jsonl, records_from_dicts, save_jsonl


class LocalHashVectorStore:
    def __init__(self, index_path: Path, dim: int = 768) -> None:
        self.index_path = index_path
        self.dim = dim
        self.records: List[EvidenceRecord] = records_from_dicts(load_jsonl(index_path))
        for record in self.records:
            if not record.vector:
                record.vector = hashed_vector(f"{record.title}\n{record.content}", dim=dim)

    def upsert(self, items: Iterable[EvidenceRecord]) -> None:
        seen = {record.record_id: record for record in self.records}
        for item in items:
            item.vector = item.vector or hashed_vector(f"{item.title}\n{item.content}", dim=self.dim)
            seen[item.record_id] = item
        self.records = list(seen.values())
        self.persist()

    def search(self, query: str, k: int = 8) -> List[EvidenceRecord]:
        q_vec = hashed_vector(query, dim=self.dim)
        scored = []
        for record in self.records:
            record.vector = record.vector or hashed_vector(f"{record.title}\n{record.content}", dim=self.dim)
            scored.append((cosine_similarity(q_vec, record.vector), record))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [record for score, record in scored[:k] if score > 0]

    def persist(self) -> None:
        save_jsonl(self.index_path, [asdict(record) for record in self.records])


class QdrantVectorStore:
    """Optional adapter stub for production deployments."""

    def __init__(self, *args, **kwargs) -> None:
        try:
            from qdrant_client import QdrantClient  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install qdrant-client to use QdrantVectorStore.") from exc
        self._client = QdrantClient(path=kwargs.get("path", "./qdrant_local"))
        raise NotImplementedError(
            "This project ships a local-hash store for runnable demo. "
            "Use the provided interface and replace it with Qdrant in production."
        )
