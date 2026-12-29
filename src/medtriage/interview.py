"""Interview session state and chat orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from medtriage.config import Settings
from medtriage.llm import LLMClient
from medtriage.prompts import FIXED_QUESTIONS, INTERVIEWER_STYLES, INTAKE_SYSTEM, REPORT_SYSTEM
from medtriage.reports import write_pdf
from medtriage.retrieval import KnowledgeIndex
from medtriage.safety import screen_message


@dataclass
class InterviewState:
    language: str = "English"
    interviewer: str = "Sarah"
    max_questions: int = 12
    asked: int = 0
    history: list[dict[str, str]] = field(default_factory=list)
    transcript: list[str] = field(default_factory=list)
    answers_en: list[str] = field(default_factory=list)
    started: bool = False
    ended: bool = False


class InterviewEngine:
    def __init__(self, settings: Settings, llm: LLMClient, index: KnowledgeIndex):
        self.settings = settings
        self.llm = llm
        self.index = index

    def start(
        self,
        language: str,
        interviewer: str,
        max_questions: int,
    ) -> tuple[InterviewState, str]:
        state = InterviewState(
            language=language or "English",
            interviewer=interviewer if interviewer in INTERVIEWER_STYLES else "Sarah",
            max_questions=max(10, min(25, int(max_questions or 12))),
            started=True,
        )
        opening = self.llm.translate(FIXED_QUESTIONS[0], state.language)
        state.asked = 1
        state.history.append({"role": "assistant", "content": opening})
        state.transcript.append(f"{state.interviewer}: {opening}")
        return state, opening

    def reply(self, state: InterviewState, user_text: str) -> tuple[InterviewState, str, bool]:
        user_text = (user_text or "").strip()
        if not state.started:
            return state, "Click Start Interview first.", False
        if state.ended:
            return state, "This interview has ended. Download the report or start a new interview.", True
        if not user_text:
            return state, "Please type or speak a response so I can continue.", False

        user_en = (
            self.llm.translate(user_text, "English", force=True)
            if state.language != "English"
            else user_text
        )
        alert = screen_message(user_en)
        state.history.append({"role": "user", "content": user_text})
        state.transcript.append(f"Patient: {user_text}")
        state.answers_en.append(user_en)

        if alert.triggered:
            guidance = self.llm.translate(alert.guidance, state.language)
            state.ended = True
            state.history.append({"role": "assistant", "content": guidance})
            state.transcript.append(f"{state.interviewer}: {guidance}")
            return state, guidance, True

        if state.asked >= state.max_questions:
            closing = self.llm.translate(
                "Thank you. The interview is complete. You can download your report now.",
                state.language,
            )
            state.ended = True
            state.history.append({"role": "assistant", "content": closing})
            state.transcript.append(f"{state.interviewer}: {closing}")
            return state, closing, True

        if state.asked < len(FIXED_QUESTIONS):
            next_question = self.llm.translate(FIXED_QUESTIONS[state.asked], state.language)
        else:
            next_question = self._next_follow_up(state, user_en)

        state.asked += 1
        state.history.append({"role": "assistant", "content": next_question})
        state.transcript.append(f"{state.interviewer}: {next_question}")
        return state, next_question, False

    def end(self, state: InterviewState) -> tuple[InterviewState, str]:
        if not state.started:
            return state, "Click Start Interview first."
        state.ended = True
        closing = self.llm.translate(
            "The interview has ended. You can download your report now.",
            state.language,
        )
        state.history.append({"role": "assistant", "content": closing})
        state.transcript.append(f"{state.interviewer}: {closing}")
        return state, closing

    def build_report(self, state: InterviewState, extra_text: str = "") -> tuple[str, Path]:
        source = "\n".join(state.transcript)
        if extra_text.strip():
            source += "\n\nUploaded document:\n" + extra_text.strip()
        query = " ".join(state.answers_en) or source
        chunks = self.index.search(query[:2000])
        context = self.index.format_context(chunks)
        messages = [
            {"role": "system", "content": REPORT_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Language: {state.language}\n"
                    f"Interviewer: {state.interviewer}\n\n"
                    f"Interview / document text:\n{source}\n\n"
                    f"Retrieved clinical notes:\n{context}"
                ),
            },
        ]
        report = self.llm.chat(messages, temperature=0.2)
        if state.language != "English":
            report = self.llm.translate(report, state.language)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_path = write_pdf(
            self.settings.exports_dir / f"interview_report_{stamp}.pdf",
            "Clinical Interview Report",
            report,
        )
        return report, pdf_path

    def analyze_document(self, file_path: str, language: str) -> tuple[str, Path]:
        from medtriage.documents import extract_text

        text = extract_text(file_path)
        if language != "English":
            text_for_search = self.llm.translate(text[:4000], "English", force=True)
        else:
            text_for_search = text
        state = InterviewState(language=language or "English", started=True, ended=True)
        state.transcript.append("Document analysis requested.")
        state.answers_en.append(text_for_search[:2000])
        return self.build_report(state, extra_text=text)

    def _next_follow_up(self, state: InterviewState, latest_answer_en: str) -> str:
        chunks = self.index.search(latest_answer_en)
        context = self.index.format_context(chunks)
        style = INTERVIEWER_STYLES[state.interviewer]
        messages = [
            {
                "role": "system",
                "content": (
                    f"{style}\n{INTAKE_SYSTEM}\n"
                    f"Selected language: {state.language}\n"
                    f"Questions asked so far: {state.asked}/{state.max_questions}\n\n"
                    f"Retrieved clinical notes:\n{context}"
                ),
            },
            {
                "role": "user",
                "content": (
                    "Interview so far:\n"
                    + "\n".join(state.transcript)
                    + "\n\nAsk the next tailored follow-up question only."
                ),
            },
        ]
        question = self.llm.chat(messages)
        if state.language != "English":
            question = self.llm.translate(question, state.language)
        return question
