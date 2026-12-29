"""Gradio interface for MedTriage AI."""

from __future__ import annotations

import gradio as gr

from medtriage.config import Settings
from medtriage.interview import InterviewEngine, InterviewState
from medtriage.llm import LLMClient
from medtriage.retrieval import KnowledgeIndex

LANGUAGES = ["English", "Hindi", "Spanish", "French", "German", "Italian"]


def build_app(settings: Settings) -> gr.Blocks:
    llm = LLMClient(settings)
    index = KnowledgeIndex(settings, llm)
    index.load_or_build()
    engine = InterviewEngine(settings, llm, index)

    def start_interview(language, question_count):
        state, opening = engine.start(language, question_count)
        chat = [{"role": "assistant", "content": opening}]
        return state, chat, opening, None

    def send_message(state, user_text, chat, audio_on):
        state = state or InterviewState()
        if not state.started:
            return state, chat, "Click Start Interview first.", None, ""
        state, answer, _done = engine.reply(state, user_text)
        chat = list(chat or [])
        chat.append({"role": "user", "content": user_text})
        chat.append({"role": "assistant", "content": answer})
        audio_path = None
        if audio_on:
            audio_path = llm.speak(answer, settings.exports_dir / "latest_reply.mp3")
        return state, chat, answer, audio_path, ""

    def make_report(state):
        state = state or InterviewState()
        if not state.transcript:
            return "Start an interview first.", None
        report, pdf_path = engine.build_report(state)
        return report, str(pdf_path)

    def analyze_file(file_obj, language):
        if file_obj is None:
            return "Upload a TXT, PDF, or DOCX file.", None
        report, pdf_path = engine.analyze_document(file_obj.name, language)
        return report, str(pdf_path)

    mode = "Live OpenAI mode" if llm.live else "Local demo mode (add OPENAI_API_KEY for live LLM)"

    with gr.Blocks(title="MedTriage AI") as demo:
        state = gr.State(InterviewState())
        gr.Markdown(
            f"""# MedTriage AI
Clinical intake assistant with FAISS retrieval, document analysis, and downloadable reports.

**Status:** {mode}

This is an educational tool. It does not diagnose, treat, or replace emergency care.
"""
        )

        with gr.Tab("Interview"):
            with gr.Row():
                language = gr.Dropdown(LANGUAGES, value="English", label="Language")
                question_count = gr.Slider(8, 25, value=12, step=1, label="Max questions")
                audio_on = gr.Checkbox(value=False, label="Speak replies (TTS)")
            start_btn = gr.Button("Start Interview", variant="primary")
            chatbot = gr.Chatbot(label="Intake conversation", height=420, type="messages")
            user_box = gr.Textbox(label="Your reply", placeholder="Describe your symptoms...")
            send_btn = gr.Button("Send")
            latest = gr.Textbox(label="Latest assistant reply", lines=4)
            audio_out = gr.Audio(label="Spoken reply", type="filepath")
            report_btn = gr.Button("Generate Report")
            report_box = gr.Textbox(label="Report", lines=12)
            report_file = gr.File(label="Download PDF")

            start_btn.click(
                start_interview,
                inputs=[language, question_count],
                outputs=[state, chatbot, latest, audio_out],
            )
            send_btn.click(
                send_message,
                inputs=[state, user_box, chatbot, audio_on],
                outputs=[state, chatbot, latest, audio_out, user_box],
            )
            user_box.submit(
                send_message,
                inputs=[state, user_box, chatbot, audio_on],
                outputs=[state, chatbot, latest, audio_out, user_box],
            )
            report_btn.click(make_report, inputs=[state], outputs=[report_box, report_file])

        with gr.Tab("Document Analysis"):
            doc_language = gr.Dropdown(LANGUAGES, value="English", label="Report language")
            upload = gr.File(label="Upload TXT / PDF / DOCX", file_types=[".txt", ".pdf", ".docx"])
            analyze_btn = gr.Button("Analyze Document", variant="primary")
            doc_report = gr.Textbox(label="Document report", lines=14)
            doc_file = gr.File(label="Download PDF")
            analyze_btn.click(
                analyze_file,
                inputs=[upload, doc_language],
                outputs=[doc_report, doc_file],
            )

        with gr.Tab("About"):
            gr.Markdown(
                """
### How it works
1. A deterministic safety screen checks for emergency red flags before any model call.
2. FAISS retrieves matching notes from `data/clinical_kb.json`.
3. The LLM asks structured intake questions and writes a summary report.
4. Reports can be exported as PDF.

### Stack
Gradio UI, FAISS vector search, OpenAI-compatible chat/embeddings/TTS, PDF/DOCX parsing.

### Limits
Not for emergencies. If you have chest pain, stroke signs, trouble breathing, or thoughts of self-harm, contact local emergency services immediately.
"""
            )

    return demo
