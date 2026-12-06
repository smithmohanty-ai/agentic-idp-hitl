"""PII redaction applied before any text reaches an extractor or a model."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE = re.compile(r"(?<!\d)(?:\+1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass
class RedactionResult:
    text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def redact(text: str) -> RedactionResult:
    """Replace SSNs, card numbers, emails and phone numbers with typed placeholders.

    Card numbers are only redacted when they pass a Luhn check, so invoice and
    PO numbers made of long digit runs are left alone.
    """
    counts: dict[str, int] = {}

    def _sub(pattern: re.Pattern[str], label: str, s: str) -> str:
        def repl(_m: re.Match[str]) -> str:
            counts[label] = counts.get(label, 0) + 1
            return f"[{label}]"

        return pattern.sub(repl, s)

    def _card_repl(m: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn_ok(digits):
            counts["CARD"] = counts.get("CARD", 0) + 1
            return "[CARD]"
        return m.group(0)

    out = _sub(_SSN, "SSN", text)
    out = _CARD_CANDIDATE.sub(_card_repl, out)
    out = _sub(_EMAIL, "EMAIL", out)
    out = _sub(_PHONE, "PHONE", out)
    return RedactionResult(text=out, counts=counts)
