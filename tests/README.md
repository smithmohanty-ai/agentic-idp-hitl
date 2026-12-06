# Tests

`pytest` runs `test_pipeline.py` (8 tests, no network):

| Test | Checks |
|---|---|
| `test_redacts_ssn_email_phone_and_luhn_valid_cards_only` | All four PII kinds are replaced; a 16-digit PO number that fails Luhn is kept |
| `test_subtotal_is_not_read_as_total` | "Subtotal" never matches the total |
| `test_clean_invoice_goes_straight_through` | A consistent invoice routes `auto` |
| `test_rule_failure_forces_review_even_when_confident` | A total mismatch routes `review` even at 0.95 confidence |
| `test_low_confidence_routes_to_review` | An unlabelled vendor (0.5) routes `review` |
| `test_pii_never_reaches_the_extractor` | The extractor only sees redacted text |
| `test_eval_report_on_sample_set` | STP 50% and one escaped error on the sample set |
| `test_lower_threshold_raises_stp` | A lower threshold sends more documents straight through |
