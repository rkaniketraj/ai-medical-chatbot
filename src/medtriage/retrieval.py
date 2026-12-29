"""FAISS knowledge retrieval over the clinical intake corpus."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np

from medtriage.config import Settings
from medtriage.llm import LLMClient


@dataclass
class RetrievedChunk:
    doc_id: str
    specialty: str
    title: str
    content: str
    score: float


class KnowledgeIndex:
    def __init__(self, settings: Settings, llm: LLMClient):
        self.settings = settings
        self.llm = llm
        self.docs: list[dict] = []
        self.index: faiss.IndexFlatIP | None = None

    def load_or_build(self) -> None:
        index_path = self.settings.index_dir / "index.faiss"
        meta_path = self.settings.index_dir / "docs.json"
        if index_path.exists() and meta_path.exists():
            self.index = faiss.read_index(str(index_path))
            self.docs = json.loads(meta_path.read_text(encoding="utf-8"))
            return
        self.build()

    def build(self) -> None:
        self.docs = json.loads(self.settings.corpus_path.read_text(encoding="utf-8"))
        texts = [
            f"{doc['specialty']} {doc['title']} {' '.join(doc.get('keywords', []))} {doc['content']}"
            for doc in self.docs
        ]
        vectors = self.llm.embed(texts)
        faiss.normalize_L2(vectors)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.settings.index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.settings.index_dir / "index.faiss"))
        (self.settings.index_dir / "docs.json").write_text(
            json.dumps(self.docs, indent=2),
            encoding="utf-8",
        )

    def search(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        if self.index is None:
            self.load_or_build()
        assert self.index is not None
        k = min(top_k or self.settings.top_k_results, len(self.docs))
        query_vec = self.llm.embed([query])
        faiss.normalize_L2(query_vec)
        scores, ids = self.index.search(query_vec, k)
        results: list[RetrievedChunk] = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:
                continue
            doc = self.docs[int(idx)]
            results.append(
                RetrievedChunk(
                    doc_id=doc["id"],
                    specialty=doc["specialty"],
                    title=doc["title"],
                    content=doc["content"],
                    score=float(score),
                )
            )
        return results

    @staticmethod
    def format_context(chunks: list[RetrievedChunk]) -> str:
        if not chunks:
            return "No matching clinical notes."
        lines = []
        for chunk in chunks:
            lines.append(
                f"[{chunk.doc_id} | {chunk.specialty}] {chunk.title}\n{chunk.content}"
            )
        return "\n\n".join(lines)
