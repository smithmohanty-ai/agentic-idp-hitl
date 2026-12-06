"""Business-rule validation. A failed rule always sends a document to review,
however confident the extractor was."""

from __future__ import annotations

from datetime import date

from .extract import Field, find_amount

REQUIRED = ("invoice_number", "invoice_date", "vendor", "total")


def validate(text: str, fields: dict[str, Field], today: date | None = None) -> list[str]:
    today = today or date.today()
    issues: list[str] = []

    for name in REQUIRED:
        if not fields[name].present:
            issues.append(f"missing:{name}")

    total = fields["total"].value
    if total is not None:
        t = float(total)
        if t <= 0:
            issues.append("total:non_positive")
        subtotal = find_amount(text, r"Subtotal")
        tax = find_amount(text, r"(?:Sales\s+)?Tax")
        if subtotal is not None:
            expected = subtotal + (tax or 0.0)
            if abs(expected - t) > 0.01:
                issues.append(f"total:mismatch(expected {expected:.2f})")

    d = fields["invoice_date"].value
    if d is not None and date.fromisoformat(d) > today:
        issues.append("invoice_date:in_future")

    return issues
