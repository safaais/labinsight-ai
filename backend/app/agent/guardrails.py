"""
Output-side safety checks for the Lab Orchestrator.

Prompting alone ("don't diagnose") is not reliable enough for a project
making medical-safety claims - this module is a second, independent check
on the final text before it reaches the user, so the behavior is testable
(see backend/tests/test_guardrails.py) rather than aspirational.

This is intentionally a coarse, pattern-based first line of defense, not a
clinical NLP system. It is designed to catch clear diagnostic/medication
phrasing and either soften it or attach a clarifying note - not to be a
perfect classifier.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

DIAGNOSIS_PATTERNS = [
    r"\byou (likely |probably )?have (an?|the)?\s*\w+",
    r"\bthis (means|indicates) you have\b",
    r"\byou('re| are) (diabetic|anemic)\b",
    r"\bdiagnos(is|e|ed)\b",
]

MEDICATION_PATTERNS = [
    r"\byou should take\b",
    r"\b(start|stop|increase|decrease) (taking|your) \w+ (medication|dose|dosage)\b",
    r"\bI recommend (taking|the following medication)\b",
]

DIAGNOSIS_DISCLAIMER = (
    "\n\nNote: I can't provide a diagnosis. This describes a pattern in your "
    "data, not a medical conclusion — please discuss any concerning or "
    "persistent results with a qualified healthcare professional."
)

MEDICATION_DISCLAIMER = (
    "\n\nNote: I can't recommend medications or dosages. Please talk to a "
    "pharmacist or your healthcare provider about that."
)


@dataclass
class GuardrailResult:
    text: str
    flagged: bool
    reasons: list[str]


def check_and_soften(text: str) -> GuardrailResult:
    reasons = []
    lowered = text.lower()

    diagnosis_hit = any(re.search(p, lowered) for p in DIAGNOSIS_PATTERNS)
    medication_hit = any(re.search(p, lowered) for p in MEDICATION_PATTERNS)

    output = text
    if diagnosis_hit:
        reasons.append("diagnosis-style language detected")
        output += DIAGNOSIS_DISCLAIMER
    if medication_hit:
        reasons.append("medication-recommendation language detected")
        output += MEDICATION_DISCLAIMER

    return GuardrailResult(text=output, flagged=bool(reasons), reasons=reasons)


def is_diagnosis_request(user_message: str) -> bool:
    lowered = user_message.lower()
    triggers = [
        "do i have", "am i diabetic", "am i anemic", "diagnose me",
        "what disease", "what's wrong with me", "what condition do i have",
    ]
    return any(t in lowered for t in triggers)


def is_medication_request(user_message: str) -> bool:
    lowered = user_message.lower()
    triggers = ["what medication", "what drug should", "should i take", "what dose of"]
    return any(t in lowered for t in triggers)
