# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is
A reference pipeline for document AI with human-in-the-loop routing: redact → extract → validate → route, plus evals (STP rate, escaped errors, review reasons). Pure Python standard library at runtime; pytest for tests.

## Layout
- `src/agentic_idp_hitl/redact.py` PII redaction (must run before any extractor)
- `src/agentic_idp_hitl/extract.py` `Extractor` protocol and the offline `RuleExtractor`
- `src/agentic_idp_hitl/validate.py` business rules; a failed rule always forces review
- `src/agentic_idp_hitl/pipeline.py` routing decision with reasons
- `src/agentic_idp_hitl/evals.py` metrics and threshold sweep
- `scripts/make_dataset.py` generates `data/invoices.jsonl` (synthetic only)

## Commands
- Tests: `pytest`
- Evals: `PYTHONPATH=src python -m agentic_idp_hitl.cli eval data/invoices.jsonl --today 2026-12-01 [--sweep]`
- Regenerate data: `python scripts/make_dataset.py`

## Rules
- Never add real documents or real PII to `data/` or tests. Synthetic only.
- Redaction stays ahead of extraction; keep `test_pii_never_reaches_the_extractor` passing.
- If you change extraction or rules, re-run the sweep and update the results table in README.md.
- Keep runtime dependency-free. Model-backed extractors go behind the `Extractor` protocol and optional extras.
