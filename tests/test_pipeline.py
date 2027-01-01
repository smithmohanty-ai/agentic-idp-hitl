from datetime import date
from pathlib import Path

import pytest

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


# Each business rule on its own: any single failure must force review.

def _doc(**overrides):
    lines = {
        "vendor": "From: Acme",
        "number": "Invoice No: A-1",
        "date": "Date: 2026-10-01",
        "total": "Total Due: $5.00",
    }
    lines.update(overrides)
    return "\n".join(v for v in lines.values() if v) + "\n"


def test_missing_required_field_forces_review():
    res = Pipeline(today=TODAY).process(_doc(number=None))
    assert res.decision.route == "review"
    assert "missing:invoice_number" in res.issues


def test_zero_total_forces_review():
    res = Pipeline(today=TODAY).process(_doc(total="Total Due: $0.00"))
    assert res.decision.route == "review"
    assert "total:non_positive" in res.issues


def test_future_invoice_date_forces_review():
    res = Pipeline(today=TODAY).process(_doc(date="Date: 2027-01-05"))
    assert res.decision.route == "review"
    assert "invoice_date:in_future" in res.issues


def test_subtotal_without_tax_line_is_checked_against_total():
    ok = Pipeline(today=TODAY).process(_doc(total="Subtotal: $10.00\nTotal Due: $10.00"))
    assert ok.issues == [] and ok.decision.route == "auto"
    bad = Pipeline(today=TODAY).process(_doc(total="Subtotal: $10.00\nTotal Due: $12.00"))
    assert "total:mismatch(expected 10.00)" in bad.issues


# A card number must be caught whatever digits sit next to it on the line.

@pytest.mark.parametrize("line, expected", [
    ("Card 4111 1111 1111 1111 12/28", "Card [CARD] 12/28"),
    ("Card 4111111111111111 12/28", "Card [CARD] 12/28"),
    ("Ref 77 4111 1111 1111 1111", "Ref 77 [CARD]"),
    ("4111111111111111 5555555555554444", "[CARD] [CARD]"),
    ("Paid 4111-1111-1111-1111 in full", "Paid [CARD] in full"),
])
def test_card_is_redacted_next_to_other_digits(line, expected):
    assert redact(line).text == expected


def test_card_match_does_not_start_inside_an_unbroken_digit_run():
    # The last 16 digits are a valid card number, but the run is one 20-digit reference.
    line = "PO 99994111111111111111"
    assert redact(line).text == line


# Evals edge case and the command line.

def test_auto_precision_is_none_when_nothing_routes_auto():
    # A threshold above 1.0 sends every document to review, so there is no
    # auto precision to report and nothing can escape.
    report, _ = evaluate(load_dataset(DATA), threshold=1.01, today=TODAY)
    assert report.stp_rate == 0.0
    assert report.auto_precision is None
    assert report.escaped_errors == 0


def test_plugged_in_extractor_confident_but_wrong_counts_as_escaped():
    # Any extractor behind the protocol gets the same evals. A wrong value at
    # high confidence still routes auto, so it must show up as an escaped
    # error, and review reasons are grouped by field without the score.
    from agentic_idp_hitl.extract import FIELDS, Field

    good = {"invoice_number": "S-1", "invoice_date": "2026-10-01", "vendor": "Acme", "total": "5.00"}

    class Stub:
        name = "stub"

        def extract(self, text):
            doc = text.split()[-1]
            vals = dict(good)
            conf = {f: 0.95 for f in FIELDS}
            if doc == "wrong":
                vals["vendor"] = "Acme Holdings"
            if doc in ("unsure-a", "unsure-b"):
                conf["total"] = 0.6 if doc == "unsure-a" else 0.7
            return {f: Field(vals[f], conf[f]) for f in FIELDS}

    data = [{"id": d, "text": f"Doc: {d}\n", "labels": good} for d in ("right", "wrong", "unsure-a", "unsure-b")]
    report, results = evaluate(data, extractor=Stub(), threshold=0.8, today=TODAY)

    assert [r.decision.route for r in results] == ["auto", "auto", "review", "review"]
    assert report.stp_rate == 0.5
    assert report.auto_precision == 0.5
    assert report.escaped_errors == 1
    assert report.field_accuracy["vendor"] == 0.75
    assert report.doc_accuracy == 0.75
    assert report.review_reasons == {"low_confidence:total": 2}


@pytest.mark.parametrize(
    "field_name, value, reason",
    [
        ("invoice_date", "12/01/2026", "invoice_date:unparseable"),
        ("invoice_date", "next Tuesday", "invoice_date:unparseable"),
        ("total", "$1,000.00", "total:unparseable"),
        ("total", "nan", "total:unparseable"),
    ],
)
def test_unparseable_value_from_plugged_in_extractor_forces_review(field_name, value, reason):
    # A model-backed extractor can return a value in the wrong shape at high
    # confidence. The pipeline must send it to review with a reason, not raise.
    from agentic_idp_hitl.extract import FIELDS, Field

    vals = {"invoice_number": "S-1", "invoice_date": "2026-10-01", "vendor": "Acme", "total": "5.00"}
    vals[field_name] = value

    class Stub:
        name = "stub"

        def extract(self, text):
            return {f: Field(vals[f], 0.95) for f in FIELDS}

    res = Pipeline(Stub(), today=TODAY).process("Doc: malformed\n")
    assert res.decision.route == "review"
    assert reason in res.decision.reasons


def test_cli_run_reads_stdin_and_reports_redactions(monkeypatch, capsys):
    import io
    import json

    from agentic_idp_hitl.cli import main

    text = "From: Acme\nInvoice No: A-1\nDate: 2020-01-01\nSSN 123-45-6789\nTotal Due: $5.00\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    assert main(["run", "-"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["route"] == "auto", out["reasons"]
    assert out["redactions"] == {"SSN": 1}
    assert out["fields"]["total"]["value"] == "5.00"


def test_cli_eval_sweep_prints_one_row_per_threshold(capsys):
    from agentic_idp_hitl.cli import main

    assert main(["eval", str(DATA), "--today", TODAY.isoformat(), "--sweep"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("| threshold | STP rate")
    rows = lines[2:]
    assert [r.split("|")[1].strip() for r in rows] == ["0.50", "0.60", "0.70", "0.80", "0.90"]


def test_unlabelled_fields_fall_back_with_lower_confidence():
    text = (
        "Northwind Paper Co\n"
        "Ref INV-4821 issued 03/15/2026\n"
        "Paper $40.00\n"
        "Toner $125.50\n"
    )
    fields = RuleExtractor().extract(text)
    assert fields["invoice_number"].value == "INV-4821" and fields["invoice_number"].confidence == 0.6
    assert fields["invoice_date"].value == "2026-03-15" and fields["invoice_date"].confidence == 0.6
    assert fields["vendor"].value == "Northwind Paper Co" and fields["vendor"].confidence == 0.5
    # With no total label, the largest dollar amount is a guess, not a read.
    assert fields["total"].value == "125.50" and fields["total"].confidence == 0.5


@pytest.mark.parametrize("raw, expected", [
    ("2026-11-03", "2026-11-03"),
    ("11/03/2026", "2026-11-03"),
    ("3 November 2026", "2026-11-03"),
    ("November 3, 2026", "2026-11-03"),
    ("3 Nov 2026", "2026-11-03"),
    ("Nov 3, 2026", "2026-11-03"),
])
def test_labelled_date_formats_normalise_to_iso(raw, expected):
    field = RuleExtractor().extract(f"Invoice Date: {raw}\n")["invoice_date"]
    assert field.value == expected and field.confidence == 0.9


def test_header_line_is_never_taken_as_vendor_and_empty_text_extracts_nothing():
    assert RuleExtractor().extract("INVOICE\nTotal: $10.00\n")["vendor"].value is None
    empty = RuleExtractor().extract("")
    assert all(not f.present and f.confidence == 0.0 for f in empty.values())
