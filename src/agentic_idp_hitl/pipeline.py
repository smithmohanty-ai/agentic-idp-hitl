"""Redact -> extract -> validate -> route.

Routing is the human-in-the-loop decision: a document goes straight through
("auto") only when every required field clears the confidence threshold and no
business rule fails. Everything else goes to a reviewer with the reasons.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .extract import FIELDS, Extractor, Field, RuleExtractor
from .redact import RedactionResult, redact
from .validate import validate


@dataclass
class Decision:
    route: str  # "auto" | "review"
    reasons: list[str] = field(default_factory=list)


@dataclass
class Result:
    doc_id: str
    redaction: RedactionResult
    fields: dict[str, Field]
    issues: list[str]
    decision: Decision

    def values(self) -> dict[str, str | None]:
        return {k: f.value for k, f in self.fields.items()}


def route(fields: dict[str, Field], issues: list[str], threshold: float) -> Decision:
    reasons = list(issues)
    for name in FIELDS:
        f = fields[name]
        if f.present and f.confidence < threshold:
            reasons.append(f"low_confidence:{name}({f.confidence:.2f})")
    return Decision("review" if reasons else "auto", reasons)


class Pipeline:
    def __init__(self, extractor: Extractor | None = None, threshold: float = 0.8, today: date | None = None):
        self.extractor = extractor or RuleExtractor()
        self.threshold = threshold
        self.today = today

    def process(self, text: str, doc_id: str = "doc") -> Result:
        red = redact(text)
        fields = self.extractor.extract(red.text)
        issues = validate(red.text, fields, today=self.today)
        decision = route(fields, issues, self.threshold)
        return Result(doc_id, red, fields, issues, decision)
