"""Deterministic pre-LLM clinical safety and emergency red-flag screening."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SafetyAlert:
    triggered: bool
    severity: str  # "none" | "urgent" | "emergency"
    category: str | None
    matched_phrase: str | None
    guidance: str


_EMERGENCY_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "self_harm_crisis",
        re.compile(
            r"\b(suicid\w*|kill myself|end my life|want to die|self[- ]?harm|overdos\w*)\b",
            re.IGNORECASE,
        ),
        (
            "EMERGENCY ALERT: If you are experiencing thoughts of self-harm or suicide, "
            "please seek immediate support. Call or text 988 (US/Canada), call 112/911, "
            "or contact Tele-MANAS at 14416 (India) / your local crisis helpline right away."
        ),
    ),
    (
        "cardiac_emergency",
        re.compile(
            r"\b(crushing chest pain|chest pain.{0,30}(arm|jaw|sweat|breath|faint)|"
            r"heart attack|severe chest tightness)\b",
            re.IGNORECASE,
        ),
        (
            "EMERGENCY ALERT: Your symptoms may indicate a serious cardiac emergency. "
            "Do not wait for an online assessment — call emergency services (911 / 112) "
            "or go to the nearest emergency department immediately."
        ),
    ),
    (
        "stroke_emergency",
        re.compile(
            r"\b(face droop\w*|slurred speech|sudden (arm|leg|one[- ]?sided) weakness|"
            r"can'?t move (my |one )?(arm|leg|side)|sudden vision loss|thunderclap headache)\b",
            re.IGNORECASE,
        ),
        (
            "EMERGENCY ALERT: Sudden neurological deficits can be signs of a stroke or "
            "intracranial emergency. Call emergency services (911 / 112) immediately and "
            "note the exact time symptoms started."
        ),
    ),
    (
        "airway_anaphylaxis",
        re.compile(
            r"\b(can'?t breathe|unable to breathe|throat (is )?closing|swollen tongue|"
            r"lips? swelling.{0,25}breath|anaphylax\w*|turning blue)\b",
            re.IGNORECASE,
        ),
        (
            "EMERGENCY ALERT: Difficulty breathing or airway swelling is a medical emergency. "
            "Call emergency services (911 / 112) immediately and use an epinephrine auto-injector "
            "if prescribed."
        ),
    ),
    (
        "severe_bleeding_or_unconsciousness",
        re.compile(
            r"\b(uncontrolled bleeding|vomiting blood|coughing up (a lot of )?blood|"
            r"black tarry stool|passed out|seizure right now)\b",
            re.IGNORECASE,
        ),
        (
            "EMERGENCY ALERT: Significant bleeding, loss of consciousness, or active seizures "
            "require urgent in-person emergency care. Please call emergency services (911 / 112) "
            "or proceed to the nearest emergency room."
        ),
    ),
)


def screen_message(text: str) -> SafetyAlert:
    """Screen free-text patient input for immediate emergency red flags."""
    cleaned = (text or "").strip()
    if not cleaned:
        return SafetyAlert(
            triggered=False,
            severity="none",
            category=None,
            matched_phrase=None,
            guidance="",
        )

    for category, pattern, guidance in _EMERGENCY_RULES:
        match = pattern.search(cleaned)
        if match:
            return SafetyAlert(
                triggered=True,
                severity="emergency",
                category=category,
                matched_phrase=match.group(0),
                guidance=guidance,
            )

    return SafetyAlert(
        triggered=False,
        severity="none",
        category=None,
        matched_phrase=None,
        guidance="",
    )
