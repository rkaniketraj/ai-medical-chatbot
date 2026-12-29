"""Interview session state and chat orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from medtriage.config import Settings
from medtriage.llm import LLMClient
from medtriage.prompts import INTAKE_SYSTEM, REPORT_SYSTEM
from medtriage.reports import write_pdf
from medtriage.retrieval import KnowledgeIndex
from medtriage.safety import screen_message


@dataclass
class InterviewState:
    language: str = "English"
    max_questions: int = 12
    asked: int = 0
    history: list[dict[str, str]] = field(default_factory=list)
    transcript: list[str] = field(default_factory=list)
    started: bool = False


class InterviewEngine:
    def __init__(self, settings: Settings, llm: LLMClient, index: KnowledgeIndex):
        self.settings = settings
        self.llm = llm
        self.index = index

    def start(self, language: str, max_questions: int) -> tuple[InterviewState, str]:
        state = InterviewState(
            language=language or "English",
            max_questions=int(max_questions or 12),
            started=True,
        )
        opening = self._ask_model(
            state,
            "Start a structured clinical intake. Greet the user, give a short disclaimer, "
            "then ask for their name, age, and main concern.",
        )
        state.asked = 1
        state.transcript.append(f"Assistant: {opening}")
        return state, opening

    def reply(self, state: InterviewState, user_text: str) -> tuple[InterviewState, str, bool]:
        user_text = (user_text or "").strip()
        if not user_text:
            return state, "Please type a response so I can continue the intake.", False

        alert = screen_message(user_text)
        state.history.append({"role": "user", "content": user_text})
        state.transcript.append(f"User: {user_text}")

        if alert.triggered:
            state.history.append({"role": "assistant", "content": alert.guidance})
            state.transcript.append(f"Assistant: {alert.guidance}")
            return state, alert.guidance, True

        remaining = max(0, state.max_questions - state.asked)
        instruction = (
            f"Continue the intake in {state.language}. "
            f"Questions asked so far: {state.asked}/{state.max_questions}. "
            f"Remaining: {remaining}. Ask one focused follow-up unless the interview should end."
        )
        if remaining <= 0:
            instruction = (
                f"The intake question limit has been reached. In {state.language}, "
                "summarize what you learned and tell the user they can generate a report."
            )

        answer = self._ask_model(state, instruction)
        state.asked += 1
        state.history.append({"role": "assistant", "content": answer})
        state.transcript.append(f"Assistant: {answer}")
        done = state.asked >= state.max_questions
        return state, answer, done

    def build_report(self, state: InterviewState, extra_text: str = "") -> tuple[str, Path]:
        source = "\n".join(state.transcript)
        if extra_text.strip():
            source += "\n\nUploaded document:\n" + extra_text.strip()
        chunks = self.index.search(source[:2000])
        context = self.index.format_context(chunks)
        messages = [
            {"role": "system", "content": REPORT_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Language: {state.language}\n\nInterview / document text:\n{source}\n\n"
                    f"Retrieved clinical notes:\n{context}"
                ),
            },
        ]
        report = self.llm.chat(messages, temperature=0.2)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_path = write_pdf(
            self.settings.exports_dir / f"intake_report_{stamp}.pdf",
            "MedTriage AI Intake Report",
            report,
        )
        return report, pdf_path

    def analyze_document(self, file_path: str, language: str) -> tuple[str, Path]:
        from medtriage.documents import extract_text

        text = extract_text(file_path)
        state = InterviewState(language=language or "English", started=True)
        state.transcript.append("Document analysis requested.")
        return self.build_report(state, extra_text=text)

    def _ask_model(self, state: InterviewState, instruction: str) -> str:
        query = state.transcript[-1] if state.transcript else instruction
        chunks = self.index.search(query)
        context = self.index.format_context(chunks)
        messages = [
            {
                "role": "system",
                "content": (
                    f"{INTAKE_SYSTEM}\nSelected language: {state.language}\n\n"
                    f"Retrieved clinical notes:\n{context}"
                ),
            },
            *state.history,
            {"role": "user", "content": instruction},
        ]
        return self.llm.chat(messages)
