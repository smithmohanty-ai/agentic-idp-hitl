from datetime import date
from pathlib import Path

from agentic_idp_hitl import Pipeline, RuleExtractor, redact
from agentic_idp_hitl.evals import evaluate, load_dataset

DATA = Path(__file__).resolve().parent.parent / "data" / "invoices.jsonl"
TODAY = date(2026, 12, 1)


def test_redacts_ssn_email_phone_and_luhn_valid_cards_only():
    r = redact("SSN 123-45-6789, mail a@b.example, call (919) 555-0142, "
               "card 4111 1111 1111 1111, PO 1234567812345678")
    assert "[SSN]" in r.text and "[EMAIL]" in r.text and "[PHONE]" in r.text
    assert "[CARD]" in r.text
    assert "1234567812345678" in r.text  # fails Luhn, so it's kept
    assert r.counts == {"SSN": 1, "CARD": 1, "EMAIL": 1, "PHONE": 1}


def test_subtotal_is_not_read_as_total():
    text = "Invoice No: X-100\nSubtotal: $100.00\nTax: $8.00\nTotal Due: $108.00\n"
    assert RuleExtractor().extract(text)["total"].value == "108.00"


def test_clean_invoice_goes_straight_through():
    text = "From: Acme\nInvoice No: A-1\nDate: 2026-10-01\nSubtotal: $10.00\nTax: $1.00\nTotal Due: $11.00\n"
    res = Pipeline(today=TODAY).process(text)
    assert res.decision.route == "auto", res.decision.reasons


def test_rule_failure_forces_review_even_when_confident():
    text = "From: Acme\nInvoice No: A-1\nDate: 2026-10-01\nSubtotal: $10.00\nTax: $1.00\nTotal Due: $99.00\n"
    res = Pipeline(today=TODAY).process(text)
    assert res.decision.route == "review"
    assert any(r.startswith("total:mismatch") for r in res.decision.reasons)


def test_low_confidence_routes_to_review():
    text = "Acme Holdings\nInvoice No: A-1\nDate: 2026-10-01\nTotal Due: $5.00\n"
    res = Pipeline(today=TODAY).process(text)
    assert res.decision.route == "review"
    assert "low_confidence:vendor(0.50)" in res.decision.reasons


def test_pii_never_reaches_the_extractor():
    seen = {}

    class Spy(RuleExtractor):
        def extract(self, text):
            seen["text"] = text
            return super().extract(text)

    Pipeline(Spy(), today=TODAY).process("From: A\nSSN 123-45-6789\nInvoice No: Q-1\nTotal: $1.00\n")
    assert "123-45-6789" not in seen["text"]


def test_eval_report_on_sample_set():
    report, _ = evaluate(load_dataset(DATA), threshold=0.8, today=TODAY)
    assert report.n_docs == 12
    assert report.stp_rate == 0.5
    assert report.escaped_errors == 1  # the misleading 'Total' line
    assert report.field_accuracy["invoice_date"] == 1.0


def test_lower_threshold_raises_stp():
    data = load_dataset(DATA)
    low, _ = evaluate(data, threshold=0.5, today=TODAY)
    high, _ = evaluate(data, threshold=0.9, today=TODAY)
    assert low.stp_rate > high.stp_rate
