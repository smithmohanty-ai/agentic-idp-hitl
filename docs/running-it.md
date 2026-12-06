# Running it on real documents

Today this runs offline on 12 synthetic invoices with a rule-based extractor. It proves the routing and the
evals. To process real documents it needs the following.

## Needed before real documents

| # | Gap | Why | Approach |
|---|---|---|---|
| 1 | A model-backed extractor | `RuleExtractor` only knows a few invoice layouts | Implement the `Extractor` protocol: take redacted text, return a value and a confidence per field. Calibrate confidence on labelled data, since a model's own score is not a probability |
| 2 | Wider redaction | Regex covers SSNs, card numbers, emails and phone numbers. Names, addresses and account numbers in free text pass through | Put a PII detection service in front of `redact()` before any text reaches an external model |
| 3 | A labelled set per document type | 12 invoices can't set a threshold | A few hundred masked real documents per type, with field-level labels |
| 4 | A review queue | `route == "review"` has nowhere to go yet | Send reviews to your work queue or case tool with the reasons shown, and save each reviewer correction as a new label |
| 5 | Escaped-error sampling | Nobody looks at `auto` documents, by design | Each week, a person checks a random sample of auto-approved documents. Track the escaped-error rate over time |
| 6 | Storage and audit | Results live in memory | Store each result (fields, confidences, reasons, route, reviewer decision) with the document ID |
| 7 | Per-field, per-type thresholds | One threshold for everything is coarse | Run the sweep per document type and per field, and re-run it after any extractor or rule change |
| 8 | A service wrapper | Only a CLI exists | A queue consumer or HTTP endpoint around `Pipeline.process`, with timeouts and retries on the model call |

## How to check it works

1. `pytest` passes, including `test_pii_never_reaches_the_extractor`.
2. On your labelled set, `agentic-idp-hitl eval <set> --sweep` gives an STP rate and an escaped-error count the
   process owner accepts.
3. A week of escaped-error sampling stays at or under the agreed rate.

## Choices to make

- The escaped-error rate the business accepts, which sets the threshold.
- Which model runs extraction, and where. Weigh this with [idp-model-economics](https://github.com/smithmohanty-ai/idp-model-economics).
- Who reviews, and how fast reviews must be done.
