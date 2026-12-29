"""OpenAI-compatible chat, embedding, translation, speech, and TTS helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from openai import OpenAI

from medtriage.config import Settings
from medtriage.prompts import TRANSLATE_SYSTEM


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: OpenAI | None = None
        if settings.has_api_key:
            kwargs = {"api_key": settings.openai_api_key}
            if settings.openai_base_url:
                kwargs["base_url"] = settings.openai_base_url
            self._client = OpenAI(**kwargs)

    @property
    def live(self) -> bool:
        return self._client is not None

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        if not self._client:
            return self._fallback_chat(messages)
        response = self._client.chat.completions.create(
            model=self.settings.chat_model,
            messages=messages,
            temperature=temperature,
        )
        return (response.choices[0].message.content or "").strip()

    def translate(self, text: str, language: str, force: bool = False) -> str:
        cleaned = (text or "").strip()
        if not cleaned or (language == "English" and not force):
            return cleaned
        if not self._client:
            return cleaned
        return self.chat(
            [
                {"role": "system", "content": TRANSLATE_SYSTEM.format(language=language)},
                {"role": "user", "content": cleaned},
            ],
            temperature=0.0,
        )

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 256), dtype=np.float32)
        backend = self.settings.embedding_backend
        if self._client and backend in {"auto", "openai"}:
            try:
                response = self._client.embeddings.create(
                    model=self.settings.embedding_model,
                    input=texts,
                )
                vectors = [item.embedding for item in response.data]
                return np.asarray(vectors, dtype=np.float32)
            except Exception:
                if backend == "openai":
                    raise
        return np.vstack([self._hash_embed(text) for text in texts]).astype(np.float32)

    def transcribe(self, audio_path: str | None) -> str:
        if not audio_path or not self._client:
            return ""
        try:
            with open(audio_path, "rb") as audio_file:
                result = self._client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                )
            return (result.text or "").strip()
        except Exception:
            return ""

    def speak(self, text: str, output_path: Path) -> Path | None:
        if not self._client or not text.strip():
            return None
        try:
            speech = self._client.audio.speech.create(
                model=self.settings.tts_model,
                voice="alloy",
                input=text[:4000],
            )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            speech.stream_to_file(str(output_path))
            return output_path
        except Exception:
            return None

    @staticmethod
    def _hash_embed(text: str, dim: int = 256) -> np.ndarray:
        vec = np.zeros(dim, dtype=np.float32)
        tokens = text.lower().split()
        if not tokens:
            return vec
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "little") % dim
            sign = 1.0 if digest[2] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = np.linalg.norm(vec)
        return vec / norm if norm else vec

    @staticmethod
    def _fallback_chat(messages: list[dict[str, str]]) -> str:
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        return (
            "Please tell me more about your main health concern, including when it started "
            f"and what makes it better or worse. You said: {last_user[:300]}"
        )
