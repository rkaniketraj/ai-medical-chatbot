"""Rebuild the FAISS index from data/clinical_kb.json."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from medtriage.config import Settings
from medtriage.llm import LLMClient
from medtriage.retrieval import KnowledgeIndex


def main() -> None:
    settings = Settings.from_env()
    index = KnowledgeIndex(settings, LLMClient(settings))
    index.build()
    print(f"Wrote FAISS index to {settings.index_dir}")


if __name__ == "__main__":
    main()
