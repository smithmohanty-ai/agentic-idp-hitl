# agentic-idp-hitl: how it works

Every document goes through four steps. PII is redacted first, so nothing downstream sees it. Four invoice
fields are then extracted with a confidence each, business rules are checked, and the document is routed. It
goes straight through only when every rule passes and every field clears the confidence threshold. Anything
else goes to a reviewer, with the reasons attached.

Also available as a [PDF](agentic-idp-hitl-overview.pdf) and [slides](agentic-idp-hitl-overview.pptx).
What it takes to run this on real documents is in [running-it.md](running-it.md).

## The pipeline

```mermaid
flowchart LR
  D[Document text] --> R[redact.py<br/>SSN, card, email, phone]
  R --> X[extract.py<br/>4 fields + confidence]
  X --> V[validate.py<br/>required fields, totals,<br/>no future dates]
  V --> Q{pipeline.py<br/>any rule failed, or a field<br/>below the threshold?}
  Q -->|no| A[auto<br/>straight through]
  Q -->|yes| H[review<br/>with reasons]
  A --> E[(evals.py<br/>STP, auto precision,<br/>escaped errors)]
  H --> E
```

| Step | Module | What it does |
|---|---|---|
| Redact | `redact.py` | Replaces SSNs, card numbers that pass a Luhn check, emails and phone numbers with typed placeholders such as `[SSN]`. Long PO numbers that fail Luhn are left alone |
| Extract | `extract.py` | `RuleExtractor` reads invoice number, date, vendor and total, each with a confidence (0.9 to 0.95 for a labelled match, 0.5 to 0.6 for a fallback guess). Any model can replace it through the `Extractor` protocol |
| Validate | `validate.py` | Fails a document when a required field is missing, the total is zero or negative, subtotal plus tax doesn't equal the total, or the invoice date is in the future |
| Route | `pipeline.py` | Sends the document to `auto` or `review` and lists every reason, such as `total:mismatch(expected 2140.00)` or `low_confidence:vendor(0.50)` |
| Measure | `evals.py` | Field and document accuracy, STP rate, auto precision, escaped errors, review reasons, and a threshold sweep |

## What the evals report

| Metric | Meaning |
|---|---|
| STP rate | Share of documents routed `auto`, with no human touch |
| Auto precision | Of the `auto` documents, the share with every field correct |
| Escaped errors | `auto` documents with at least one wrong field. Nobody reviewed these |
| Review reasons | Count of each reason, which shows what drives reviewer load |

On the 12 synthetic invoices at threshold 0.8: STP 50%, auto precision 83%, one escaped error, document accuracy
83%.

## Threshold and escaped errors

```mermaid
flowchart TB
  T[Confidence threshold] -->|lower| L[More documents go straight through<br/>STP 75% at 0.5]
  T -->|higher| U[More documents go to review<br/>STP 50% at 0.8 and 0.9]
  L --> C{Escaped errors}
  U --> C
  C --> N[Still 1 at every threshold:<br/>a confident wrong total.<br/>Fix with a rule or a better extractor]
```

The escaped error is an invoice whose only "Total" line is a $50 deposit, while the amount due sits in free text.
The extractor reads $50 with high confidence and no rule fires, so no threshold catches it. A rule such as "the
total must match a payment amount stated elsewhere" or a better extractor would.

## Modules

Module notes: [src/agentic_idp_hitl/README.md](../src/agentic_idp_hitl/README.md). Tests:
[tests/README.md](../tests/README.md).
