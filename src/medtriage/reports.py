"""Generate downloadable clinical-style summary PDFs."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def write_pdf(path: Path, title: str, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(datetime.now().strftime("%Y-%m-%d %H:%M"), styles["Normal"]),
        Spacer(1, 12),
    ]
    for block in body.split("\n"):
        story.append(Paragraph(block.replace("&", "&amp;") or "&nbsp;", styles["BodyText"]))
        story.append(Spacer(1, 4))
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Disclaimer: Educational intake summary only. Not a medical diagnosis or treatment plan.",
            styles["Italic"],
        )
    )
    doc.build(story)
    return path
