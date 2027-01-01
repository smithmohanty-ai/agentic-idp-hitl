# agentic_idp_hitl package

Runtime code uses the Python standard library only. Data flows top to bottom through this table.

| Module | Main entry points | Notes |
|---|---|---|
| `redact.py` | `redact(text) -> RedactionResult` | Replaces SSNs, Luhn-valid card numbers, emails and phone numbers with `[SSN]`, `[CARD]`, `[EMAIL]`, `[PHONE]`, and counts each kind. Runs before extraction |
| `extract.py` | `Extractor` protocol, `RuleExtractor`, `Field`, `FIELDS` | Fields: `invoice_number`, `invoice_date`, `vendor`, `total`. Labelled matches score 0.9 to 0.95; fallbacks 0.5 to 0.6; missing fields 0. Totals check `Total Due`, `Amount Due`, `Grand Total`, then `Total`, with a word boundary so "Subtotal" doesn't match |
| `validate.py` | `validate(text, fields, today) -> list[str]` | Reasons: `missing:<field>`, `total:non_positive`, `total:mismatch(expected X)`, `invoice_date:in_future`, and `total:unparseable` or `invoice_date:unparseable` when a plugged-in extractor returns a value in the wrong shape |
| `pipeline.py` | `Pipeline(extractor, threshold, today).process(text, doc_id) -> Result` | `route()` returns `auto` only with no issues and every present field at or above the threshold |
| `evals.py` | `load_dataset`, `evaluate`, `sweep`, `EvalReport` | Compares against `labels` in the JSONL, normalising case and spaces |
| `cli.py` | `agentic-idp-hitl run <file or ->`, `agentic-idp-hitl eval <jsonl> [--sweep] [--today YYYY-MM-DD]` | `--today` pins the date so the future-date rule is reproducible |

To add a model, implement `Extractor` (a `name` and `extract(text) -> dict[str, Field]`) and pass it to
`Pipeline`. The evals run against it unchanged.
