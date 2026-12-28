# Tests

`pytest` runs `test_pipeline.py` (no network):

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
| `test_missing_required_field_forces_review` | An invoice with no invoice number routes `review` with `missing:invoice_number` |
| `test_zero_total_forces_review` | A $0.00 total routes `review` with `total:non_positive` |
| `test_future_invoice_date_forces_review` | An invoice dated after today routes `review` with `invoice_date:in_future` |
| `test_subtotal_without_tax_line_is_checked_against_total` | With no tax line, the total must equal the subtotal |
| `test_card_is_redacted_next_to_other_digits` | A card is still caught when an expiry date, a reference or a second card sits beside it, and the spacing around it is kept |
| `test_card_match_does_not_start_inside_an_unbroken_digit_run` | A 20-digit reference is kept even if its last 16 digits would pass as a card |
| `test_auto_precision_is_none_when_nothing_routes_auto` | When every document goes to review, auto precision is `None` (not 0%) and nothing escapes |
| `test_plugged_in_extractor_confident_but_wrong_counts_as_escaped` | An extractor plugged in through the `Extractor` protocol is scored the same way: a wrong vendor at 0.95 confidence routes `auto` and counts as an escaped error, and low-confidence reasons are grouped by field without the score |
| `test_cli_run_reads_stdin_and_reports_redactions` | `run -` reads stdin and prints the route, fields and redaction counts as JSON |
| `test_cli_eval_sweep_prints_one_row_per_threshold` | `eval --sweep` prints the Markdown trade-off table with one row per threshold |
| `test_unlabelled_fields_fall_back_with_lower_confidence` | Without labels, the extractor falls back to an `INV-` number, a bare date, the first line as vendor and the largest dollar amount, each at a confidence below the default threshold |
| `test_labelled_date_formats_normalise_to_iso` | Each supported date format after `Invoice Date:` becomes an ISO date at 0.9 |
| `test_header_line_is_never_taken_as_vendor_and_empty_text_extracts_nothing` | An "INVOICE" header is not a vendor, and empty text yields no fields at 0.0 |
