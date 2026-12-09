# Test results

Backend suite run inside the production Docker image (Tesseract 5.5 installed, so the OCR tests run), on linux, Python 3.12:

**135 passed in 32.37s** · line coverage **93%** (3333/3599 statements)

Reproduce: `cd api && pytest --cov=.` (locally, OCR tests are skipped if `tesseract` is not installed). The frontend is checked with `npx tsc --noEmit`, `npm run lint` and `npm run build`, which all pass.

## Suites

| Test file | Tests | Covers |
|---|---|---|
| `tests/documentsio/test_documents_api.py` | 10 | Multi-file upload with background processing, partial rejection, size limit, status and pages, owner isolation, failed file reprocessing, reprocess conflict, authentication |
| `tests/extractionio/test_invoices_api.py` | 8 | Invoice list/detail, corrections with audit trail, approve/reject |
| `tests/extractionio/test_pipeline.py` | 6 | End-to-end extraction pipeline: LLM, column mapping, rule fallback, status transitions |
| `tests/searchio/test_search_api.py` | 7 | Keyword, semantic and hybrid search, filters, semantic fallback |
| `tests/validationio/test_cross_verification.py` | 3 | PDF-to-Excel cross-verification and invalid comparison requests (same, foreign or unfinished documents) |
| `tests/validationio/test_rules.py` | 13 | Missing fields, bad numbers, totals and line maths, dates, currency, duplicates, low confidence |
| `tests/documentsio/test_parsers.py` | 17 | Digital PDF, OCR fallback (scanned PDF, PNG), multi-frame TIFF, XLSX/XLS multi-sheet, CSV encodings and delimiters, corrupted/encrypted files |
| `tests/documentsio/test_upload_validation.py` | 15 | Upload checks: magic bytes, extension/content mismatch, disallowed types, empty, damaged archives, binary CSV |
| `tests/extractionio/test_column_mapper.py` | 5 | Spreadsheet column mapping to invoice fields |
| `tests/extractionio/test_llm_client.py` | 10 | Claude call: structured output, refusal, max_tokens, rate limit and server errors, schema mismatch (fake client) |
| `tests/extractionio/test_normalize.py` | 34 | Amount, date and currency normalisation (no guessing) |
| `tests/extractionio/test_splitter.py` | 6 | Page windows and merging invoices split across windows |
| `tests/test_home.py` | 1 | API root serves the docs |

## Coverage by app

| App | Statements | Covered |
|---|---|---|
| `accountsio` | 80 | 65% |
| `documentsio` | 930 | 91% |
| `extractionio` | 942 | 93% |
| `searchio` | 179 | 83% |
| `validationio` | 498 | 94% |

Failure scenarios covered include corrupted, encrypted, empty and mismatched files, LLM refusals, truncation, rate limits and schema errors, reprocessing failed jobs, and access to another user's documents.

<details><summary>All passing tests</summary>

```
tests/documentsio/test_documents_api.py::test_requires_authentication
tests/documentsio/test_documents_api.py::test_upload_multiple_files_processes_in_background
tests/documentsio/test_documents_api.py::test_partial_rejection
tests/documentsio/test_documents_api.py::test_all_rejected_returns_400
tests/documentsio/test_documents_api.py::test_large_pdf_is_chunked
tests/documentsio/test_documents_api.py::test_corrupted_file_marked_failed_and_reprocessable
tests/documentsio/test_documents_api.py::test_duplicate_file_is_linked
tests/documentsio/test_documents_api.py::test_status_pages_and_owner_isolation
tests/documentsio/test_documents_api.py::test_list_filters
tests/documentsio/test_documents_api.py::test_reprocess_conflict_while_running
tests/extractionio/test_invoices_api.py::test_list_detail_and_filters
tests/extractionio/test_invoices_api.py::test_correction_fixes_issue_and_records_audit
tests/extractionio/test_invoices_api.py::test_correction_validation_errors
tests/extractionio/test_invoices_api.py::test_line_item_correction
tests/extractionio/test_invoices_api.py::test_clear_field_with_null
tests/extractionio/test_invoices_api.py::test_approve_and_reject
tests/extractionio/test_invoices_api.py::test_other_users_cannot_touch_invoice
tests/extractionio/test_invoices_api.py::test_issue_resolve_endpoint
tests/extractionio/test_pipeline.py::test_llm_extraction_clean_invoice
tests/extractionio/test_pipeline.py::test_llm_inconsistent_totals_flagged
tests/extractionio/test_pipeline.py::test_multi_invoice_pdf_windows
tests/extractionio/test_pipeline.py::test_refusal_fails_document_without_retry
tests/extractionio/test_pipeline.py::test_rules_fallback_without_llm
tests/extractionio/test_pipeline.py::test_csv_register_uses_column_mapping
tests/searchio/test_search_api.py::test_keyword_search_by_number_and_supplier
tests/searchio/test_search_api.py::test_page_hits_have_highlighted_snippets
tests/searchio/test_search_api.py::test_filters
tests/searchio/test_search_api.py::test_semantic_falls_back_when_not_configured
tests/searchio/test_search_api.py::test_semantic_and_hybrid
tests/searchio/test_search_api.py::test_semantic_error_degrades
tests/searchio/test_search_api.py::test_query_required
tests/validationio/test_cross_verification.py::test_pdf_vs_excel
tests/validationio/test_cross_verification.py::test_tolerance
tests/validationio/test_cross_verification.py::test_rejects_same_or_foreign_or_unfinished
tests/validationio/test_rules.py::test_clean_invoice_is_auto_approved
tests/validationio/test_rules.py::test_missing_fields
tests/validationio/test_rules.py::test_total_mismatch
tests/validationio/test_rules.py::test_rounding_within_tolerance_passes
tests/validationio/test_rules.py::test_line_items_mismatch_and_line_math
tests/validationio/test_rules.py::test_line_items_compared_to_total_when_no_subtotal_or_tax
tests/validationio/test_rules.py::test_invalid_numbers_and_dates
tests/validationio/test_rules.py::test_unparseable_raw_value_reported_as_invalid
tests/validationio/test_rules.py::test_credit_note_negative_amounts_allowed
tests/validationio/test_rules.py::test_duplicate_invoice_across_documents
tests/validationio/test_rules.py::test_duplicate_file_and_no_invoice
tests/validationio/test_rules.py::test_low_confidence
tests/validationio/test_rules.py::test_revalidation_replaces_open_issues_and_keeps_approval
tests/documentsio/test_parsers.py::test_digital_pdf_multi_page_uses_text_layer
tests/documentsio/test_parsers.py::test_pdf_page_range
tests/documentsio/test_parsers.py::test_corrupted_pdf
tests/documentsio/test_parsers.py::test_encrypted_pdf
tests/documentsio/test_parsers.py::test_scanned_pdf_page_falls_back_to_ocr
tests/documentsio/test_parsers.py::test_corrupted_image
tests/documentsio/test_parsers.py::test_png_ocr
tests/documentsio/test_parsers.py::test_multi_frame_tiff
tests/documentsio/test_parsers.py::test_xlsx_multiple_sheets_with_header_detection
tests/documentsio/test_parsers.py::test_xlsx_with_title_rows_above_header
tests/documentsio/test_parsers.py::test_all_empty_workbook
tests/documentsio/test_parsers.py::test_corrupted_xlsx
tests/documentsio/test_parsers.py::test_csv_semicolon_and_cp1252
tests/documentsio/test_parsers.py::test_csv_utf8_bom
tests/documentsio/test_parsers.py::test_csv_header_only_is_empty
tests/documentsio/test_parsers.py::test_preamble_rows_with_blank_cells_are_json_safe
tests/documentsio/test_parsers.py::test_tesseract_is_single_threaded_per_worker
tests/documentsio/test_upload_validation.py::test_detects_pdf
tests/documentsio/test_upload_validation.py::test_detects_png_and_uppercase_extension
tests/documentsio/test_upload_validation.py::test_detects_xlsx
tests/documentsio/test_upload_validation.py::test_detects_xls_by_ole2_signature
tests/documentsio/test_upload_validation.py::test_xlsx_content_with_xls_extension_is_rejected
tests/documentsio/test_upload_validation.py::test_csv_plain_text_accepted
tests/documentsio/test_upload_validation.py::test_csv_with_binary_content_rejected
tests/documentsio/test_upload_validation.py::test_extension_content_mismatch_rejected
tests/documentsio/test_upload_validation.py::test_disallowed_extensions[evil.exe]
tests/documentsio/test_upload_validation.py::test_disallowed_extensions[script.js]
tests/documentsio/test_upload_validation.py::test_disallowed_extensions[noext]
tests/documentsio/test_upload_validation.py::test_empty_file_rejected
tests/documentsio/test_upload_validation.py::test_garbage_with_pdf_extension_is_corrupted
tests/documentsio/test_upload_validation.py::test_damaged_zip_is_corrupted
tests/documentsio/test_upload_validation.py::test_size_limit
tests/extractionio/test_column_mapper.py::test_map_columns_synonyms
tests/extractionio/test_column_mapper.py::test_register_one_row_per_invoice
tests/extractionio/test_column_mapper.py::test_line_item_rows_grouped_by_invoice
tests/extractionio/test_column_mapper.py::test_unrecognised_sheet_returns_none
tests/extractionio/test_column_mapper.py::test_ambiguous_date_lowers_confidence
tests/extractionio/test_llm_client.py::test_request_shape
tests/extractionio/test_llm_client.py::test_nulls_are_preserved
tests/extractionio/test_llm_client.py::test_refusal_raises
tests/extractionio/test_llm_client.py::test_truncated_output_raises
tests/extractionio/test_llm_client.py::test_schema_mismatch_is_retryable
tests/extractionio/test_llm_client.py::test_fallback_detected
tests/extractionio/test_llm_client.py::test_api_errors_mapped[exc0-True]
tests/extractionio/test_llm_client.py::test_api_errors_mapped[exc1-True]
tests/extractionio/test_llm_client.py::test_api_errors_mapped[exc2-False]
tests/extractionio/test_llm_client.py::test_api_errors_mapped[exc3-True]
tests/extractionio/test_normalize.py::test_parse_amount[1,234.56-1234.56]
tests/extractionio/test_normalize.py::test_parse_amount[1.234,56-1234.56]
tests/extractionio/test_normalize.py::test_parse_amount[$1,234.56-1234.56]
tests/extractionio/test_normalize.py::test_parse_amount[12,50-12.50]
tests/extractionio/test_normalize.py::test_parse_amount[1,234-1234]
tests/extractionio/test_normalize.py::test_parse_amount[(12.00)--12.00]
tests/extractionio/test_normalize.py::test_parse_amount[-5--5]
tests/extractionio/test_normalize.py::test_parse_amount[110-110]
tests/extractionio/test_normalize.py::test_parse_amount[99.995-99.995]
tests/extractionio/test_normalize.py::test_parse_amount[\u20ac 2.000.000-2000000]
tests/extractionio/test_normalize.py::test_parse_amount[USD 10.5-10.5]
tests/extractionio/test_normalize.py::test_parse_amount_rejects_non_numbers[None]
tests/extractionio/test_normalize.py::test_parse_amount_rejects_non_numbers[]
tests/extractionio/test_normalize.py::test_parse_amount_rejects_non_numbers[n/a]
tests/extractionio/test_normalize.py::test_parse_amount_rejects_non_numbers[abc]
tests/extractionio/test_normalize.py::test_parse_amount_rejects_non_numbers[True]
tests/extractionio/test_normalize.py::test_parse_date[2024-03-15-expected0-False]
tests/extractionio/test_normalize.py::test_parse_date[15/03/2024-expected1-False]
tests/extractionio/test_normalize.py::test_parse_date[03/15/2024-expected2-False]
tests/extractionio/test_normalize.py::test_parse_date[03/04/2024-expected3-True]
tests/extractionio/test_normalize.py::test_parse_date[15 March 2024-expected4-False]
tests/extractionio/test_normalize.py::test_parse_date[Mar 5, 2024-expected5-False]
tests/extractionio/test_normalize.py::test_parse_date[2024-03-15T10:00:00-expected6-False]
tests/extractionio/test_normalize.py::test_parse_date_invalid
tests/extractionio/test_normalize.py::test_currency[usd-USD]
tests/extractionio/test_normalize.py::test_currency[\u20ac-EUR]
tests/extractionio/test_normalize.py::test_currency[US$-USD]
tests/extractionio/test_normalize.py::test_currency[XYZ-None]
tests/extractionio/test_normalize.py::test_currency[-None]
tests/extractionio/test_normalize.py::test_rule_based_invoice_number[Invoice Number: INV-2024-001-INV-2024-001]
tests/extractionio/test_normalize.py::test_rule_based_invoice_number[INVOICE INV-0007  Supplier: Acme-INV-0007]
tests/extractionio/test_normalize.py::test_rule_based_invoice_number[Invoice #: 55012-55012]
tests/extractionio/test_normalize.py::test_rule_based_invoice_number[Tax Invoice No. A/123-A/123]
tests/extractionio/test_normalize.py::test_rule_based_invoice_number[Invoice Date: 2024-03-15\nInvoice No: X9-X9]
tests/extractionio/test_splitter.py::test_windows_respect_char_and_page_limits
tests/extractionio/test_splitter.py::test_windows_skip_blank_pages_and_split_giant_page
tests/extractionio/test_splitter.py::test_windows_cut_at_invoice_boundary
tests/extractionio/test_splitter.py::test_merge_same_invoice_across_windows
tests/extractionio/test_splitter.py::test_continuation_fragment_without_number_is_merged
tests/extractionio/test_splitter.py::test_distinct_invoices_not_merged
tests/test_home.py::test_root_serves_swagger_docs
```

</details>
