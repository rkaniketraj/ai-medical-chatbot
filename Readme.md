# MedTriage AI

**Author: Aniket Raj** ([github.com/rkaniketraj](https://github.com/rkaniketraj))

MedTriage AI is a clinical intake assistant. It runs a structured interview, retrieves supporting notes from a FAISS knowledge base, analyzes uploaded documents, and exports a PDF summary.

This is an educational tool. It does not diagnose, prescribe, or replace emergency care.

## Features

- Structured intake chat with configurable question count (8–25)
- Emergency red-flag screening before the model replies
- FAISS retrieval over a local clinical knowledge corpus
- Multilingual replies: English, Hindi, Spanish, French, German, Italian
- Optional text-to-speech for assistant answers
- Document analysis for TXT, PDF, and DOCX
- PDF report export
- Docker Compose deployment
- Local demo mode if `OPENAI_API_KEY` is missing

## Project layout

```
medtriage-ai/
├── app.py
├── data/clinical_kb.json
├── scripts/build_index.py
├── src/medtriage/
│   ├── config.py
│   ├── safety.py
│   ├── llm.py
│   ├── retrieval.py
│   ├── documents.py
│   ├── reports.py
│   ├── prompts.py
│   ├── interview.py
│   └── ui.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Setup

```bash
git clone https://github.com/rkaniketraj/ai-medical-chatbot.git
cd ai-medical-chatbot
copy .env.example .env
```

Put your key in `.env`:

```
OPENAI_API_KEY=your-key
```

### Local run

```bash
py -m pip install -r requirements.txt
py scripts/build_index.py
py app.py
```

Open http://localhost:7860

### Docker

```bash
docker compose up --build
```

## Usage

1. **Interview** — start intake, answer questions, then generate a report.
2. **Document Analysis** — upload a file and generate a summary.
3. **About** — architecture and safety notes.

## Disclaimer

If you have chest pain, stroke symptoms, trouble breathing, severe bleeding, or thoughts of self-harm, contact local emergency services immediately.
