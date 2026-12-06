"""Field extraction with per-field confidence.

`RuleExtractor` is a deterministic baseline so the whole pipeline and its evals
run offline. Any model-backed extractor only has to implement the `Extractor`
protocol (return a dict of `Field`) to drop into the same pipeline and evals.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

FIELDS = ("invoice_number", "invoice_date", "vendor", "total")


@dataclass(frozen=True)
class Field:
    value: str | None
    confidence: float  # 0.0 - 1.0

    @property
    def present(self) -> bool:
        return self.value is not None


class Extractor(Protocol):
    name: str

    def extract(self, text: str) -> dict[str, Field]: ...


_MONEY = r"([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})|[0-9]+\.[0-9]{2})"


def _norm_money(s: str) -> str:
    return f"{float(s.replace(',', '')):.2f}"


def _norm_date(s: str) -> str | None:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


class RuleExtractor:
    name = "rules-v1"

    def extract(self, text: str) -> dict[str, Field]:
        return {
            "invoice_number": self._invoice_number(text),
            "invoice_date": self._date(text),
            "vendor": self._vendor(text),
            "total": self._total(text),
        }

    @staticmethod
    def _invoice_number(text: str) -> Field:
        m = re.search(r"Invoice\s*(?:No\.?|Number|#)\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,})", text, re.I)
        if m:
            return Field(m.group(1).upper(), 0.95)
        m = re.search(r"\b(INV-?\d{3,})\b", text, re.I)
        if m:
            return Field(m.group(1).upper(), 0.6)
        return Field(None, 0.0)

    @staticmethod
    def _date(text: str) -> Field:
        m = re.search(r"(?:Invoice\s+)?Date\s*:\s*([^\n]+)", text, re.I)
        if m:
            d = _norm_date(m.group(1))
            if d:
                return Field(d, 0.9)
        m = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b", text)
        if m:
            d = _norm_date(m.group(1))
            if d:
                return Field(d, 0.6)
        return Field(None, 0.0)

    @staticmethod
    def _vendor(text: str) -> Field:
        m = re.search(r"^(?:From|Vendor|Supplier)\s*:\s*(.+)$", text, re.I | re.M)
        if m:
            return Field(m.group(1).strip(), 0.9)
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
        if first and not re.search(r"invoice", first, re.I):
            return Field(first, 0.5)
        return Field(None, 0.0)

    @staticmethod
    def _total(text: str) -> Field:
        # Strongest label first; \b stops "Subtotal" from matching "Total".
        for label in (r"Total\s+Due", r"Amount\s+Due", r"Grand\s+Total", r"Total"):
            m = re.search(r"\b" + label + r"\s*:?\s*(?:USD\s*)?\$?\s*" + _MONEY, text, re.I)
            if m:
                return Field(_norm_money(m.group(1)), 0.95)
        amounts = [_norm_money(a) for a in re.findall(r"\$\s*" + _MONEY, text)]
        if amounts:
            return Field(max(amounts, key=float), 0.5)
        return Field(None, 0.0)


def find_amount(text: str, label: str) -> float | None:
    """Return the amount on a labelled line such as 'Subtotal: $100.00'."""
    m = re.search(r"\b" + label + r"\s*:?\s*(?:USD\s*)?\$?\s*" + _MONEY, text, re.I)
    return float(m.group(1).replace(",", "")) if m else None
