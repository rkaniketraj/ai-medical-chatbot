"""Gradio interface matching the original interview / upload / description flow."""

from __future__ import annotations

import gradio as gr

from medtriage.config import Settings
from medtriage.interview import InterviewEngine, InterviewState
from medtriage.llm import LLMClient
from medtriage.retrieval import KnowledgeIndex

LANGUAGES = ["English", "Hindi", "Spanish", "French", "German", "Italian"]
INTERVIEWERS = ["Sarah", "Aaron"]


def build_app(settings: Settings) -> gr.Blocks:
    llm = LLMClient(settings)
    index = KnowledgeIndex(settings, llm)
    index.load_or_build()
    engine = InterviewEngine(settings, llm, index)

    def start_interview(language, interviewer, question_count, audio_on):
        state, opening = engine.start(language, interviewer, question_count)
        chat = [{"role": "assistant", "content": opening}]
        audio_path = llm.speak(opening, settings.exports_dir / "latest_reply.mp3") if audio_on else None
        return state, chat, "", audio_path, None, ""

    def send_message(state, user_text, voice_clip, chat, audio_on):
        state = state or InterviewState()
        spoken = llm.transcribe(voice_clip) if audio_on and voice_clip else ""
        message = (user_text or "").strip() or spoken
        if not state.started:
            return state, chat, "Click Start Interview first.", None, "", None, "", None
        state, answer, done = engine.reply(state, message)
        chat = list(chat or [])
        if message:
            chat.append({"role": "user", "content": message})
        chat.append({"role": "assistant", "content": answer})
        audio_path = llm.speak(answer, settings.exports_dir / "latest_reply.mp3") if audio_on else None
        report_text, report_file = ("", None)
        if done:
            report_text, pdf_path = engine.build_report(state)
            report_file = str(pdf_path)
        return state, chat, answer, audio_path, "", None, report_text, report_file

    def end_interview(state):
        state = state or InterviewState()
        state, closing = engine.end(state)
        report_text, pdf_path = ("", None)
        if state.transcript:
            report_text, path = engine.build_report(state)
            pdf_path = str(path)
        chat_note = closing
        return state, chat_note, report_text, pdf_path

    def generate_report(state):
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

    with gr.Blocks(title="AI Medical Chatbot - Interviewer") as demo:
        state = gr.State(InterviewState())
        gr.Markdown(
            """# AI Medical Chatbot - Interviewer
Structured clinical interviews, multilingual support, document-based reports, and FAISS retrieval.
This is an educational tool and not a diagnosis.
"""
        )

        with gr.Tab("Interview"):
            with gr.Row():
                language = gr.Dropdown(LANGUAGES, value="English", label="Language")
                interviewer = gr.Dropdown(INTERVIEWERS, value="Sarah", label="Interviewer")
                question_count = gr.Slider(10, 25, value=12, step=1, label="Number of questions")
                audio_on = gr.Checkbox(value=False, label="Enable audio")
            start_btn = gr.Button("Start Interview", variant="primary")
            chatbot = gr.Chatbot(label="Interview", height=420, type="messages")
            user_box = gr.Textbox(label="Your reply", placeholder="Type your answer...")
            voice_clip = gr.Audio(label="Or speak your answer", sources=["microphone"], type="filepath")
            with gr.Row():
                send_btn = gr.Button("Send")
                end_btn = gr.Button("End Interview")
            latest = gr.Textbox(label="Latest interviewer message", lines=3)
            audio_out = gr.Audio(label="Spoken reply", type="filepath")
            report_btn = gr.Button("Download Report")
            report_box = gr.Textbox(label="Report", lines=12)
            report_file = gr.File(label="Download PDF")

            start_btn.click(
                start_interview,
                inputs=[language, interviewer, question_count, audio_on],
                outputs=[state, chatbot, latest, audio_out, report_file, report_box],
            )
            send_btn.click(
                send_message,
                inputs=[state, user_box, voice_clip, chatbot, audio_on],
                outputs=[state, chatbot, latest, audio_out, user_box, voice_clip, report_box, report_file],
            )
            user_box.submit(
                send_message,
                inputs=[state, user_box, voice_clip, chatbot, audio_on],
                outputs=[state, chatbot, latest, audio_out, user_box, voice_clip, report_box, report_file],
            )
            end_btn.click(
                end_interview,
                inputs=[state],
                outputs=[state, latest, report_box, report_file],
            )
            report_btn.click(generate_report, inputs=[state], outputs=[report_box, report_file])

        with gr.Tab("Upload Document"):
            doc_language = gr.Dropdown(LANGUAGES, value="English", label="Language")
            upload = gr.File(label="Upload patient document", file_types=[".txt", ".pdf", ".docx"])
            analyze_btn = gr.Button("Generate Report", variant="primary")
            doc_report = gr.Textbox(label="Clinical report", lines=14)
            doc_file = gr.File(label="Download report")
            analyze_btn.click(
                analyze_file,
                inputs=[upload, doc_language],
                outputs=[doc_report, doc_file],
            )

        with gr.Tab("Description"):
            gr.Markdown(
                """
### Interview
1. Click **Start Interview**.
2. Choose language, interviewer (Sarah or Aaron), question count (10–25), and audio if wanted.
3. Answer the first four questions: name, age, location, and occupation.
4. Continue with tailored follow-up questions by text or voice.
5. Click **End Interview** at any time, or finish the question set.
6. Download the generated report.

### Upload Document
1. Upload a patient document (TXT, PDF, or DOCX).
2. Select a language and click **Generate Report**.
3. Download the resulting clinical report.

### Notes
Questions and reports are shown in the selected language. User answers are translated to English for retrieval and processing when needed.
"""
            )

    return demo
