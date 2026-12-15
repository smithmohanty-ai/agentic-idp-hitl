"""PII redaction applied before any text reaches an extractor or a model."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE = re.compile(r"(?<!\d)(?:\+1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
_DIGIT_GROUPS = re.compile(r"\b\d+(?:[ -]\d+)*\b")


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


def _card_spans(run: str) -> list[tuple[int, int]]:
    """Find card numbers in a run of digit groups such as '4111 1111 1111 1111 12'.

    Every stretch of whole groups holding 13 to 19 digits is checked, so an expiry
    date or reference next to a card can't hide it. A group is never split, so a
    long unbroken reference isn't matched on part of its digits. Overlapping
    matches are merged, which errs towards redacting too much.
    """
    groups = list(re.finditer(r"\d+", run))
    spans: list[tuple[int, int]] = []
    for i, first in enumerate(groups):
        digits = ""
        end = None
        for g in groups[i:]:
            digits += g.group()
            if len(digits) > 19:
                break
            if len(digits) >= 13 and _luhn_ok(digits):
                end = g.end()
        if end is None:
            continue
        if spans and first.start() < spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((first.start(), end))
    return spans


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
        run = m.group(0)
        spans = _card_spans(run)
        if spans:
            counts["CARD"] = counts.get("CARD", 0) + len(spans)
        for start, end in reversed(spans):
            run = run[:start] + "[CARD]" + run[end:]
        return run

    out = _sub(_SSN, "SSN", text)
    out = _DIGIT_GROUPS.sub(_card_repl, out)
    out = _sub(_EMAIL, "EMAIL", out)
    out = _sub(_PHONE, "PHONE", out)
    return RedactionResult(text=out, counts=counts)
