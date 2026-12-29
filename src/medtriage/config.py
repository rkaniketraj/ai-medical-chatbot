"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_base_url: str | None
    chat_model: str
    embedding_model: str
    tts_model: str
    embedding_backend: str
    corpus_path: Path
    index_dir: Path
    exports_dir: Path
    top_k_results: int
    server_name: str
    server_port: int

    @property
    def has_api_key(self) -> bool:
        key = self.openai_api_key.strip()
        return bool(key) and not key.lower().startswith("enter ")

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "Settings":
        load_dotenv(dotenv_path=env_path or PROJECT_ROOT / ".env", override=False)

        def _resolve_path(raw: str, default_rel: str) -> Path:
            candidate = Path(raw) if raw else Path(default_rel)
            return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate

        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip() or None,
            chat_model=os.getenv("CHAT_MODEL", "gpt-4o-mini").strip(),
            embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip(),
            tts_model=os.getenv("TTS_MODEL", "tts-1").strip(),
            embedding_backend=os.getenv("EMBEDDING_BACKEND", "auto").strip().lower(),
            corpus_path=_resolve_path(os.getenv("CORPUS_PATH", ""), "data/clinical_kb.json"),
            index_dir=_resolve_path(os.getenv("INDEX_DIR", ""), "storage/faiss_index"),
            exports_dir=_resolve_path(os.getenv("EXPORTS_DIR", ""), "exports"),
            top_k_results=max(1, int(os.getenv("TOP_K_RESULTS", "4"))),
            server_name=os.getenv("GRADIO_SERVER_NAME", "0.0.0.0").strip(),
            server_port=int(os.getenv("GRADIO_SERVER_PORT", "7860")),
        )
