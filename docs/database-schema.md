# Database schema

PostgreSQL 17 with the `vector` extension (pgvector). The tables belong to the Django apps that
own them: `documentsio`, `extractionio` and `validationio`. The user table is Django's
`auth_user`, and API tokens are stored in `authtoken_token`.

```mermaid
erDiagram
    auth_user ||--o{ Document : owns
    Document ||--o{ DocumentPage : "pages"
    Document ||--o{ ProcessingEvent : "events"
    Document ||--o{ Invoice : "invoices"
    Document ||--o{ ValidationIssue : "issues"
    Document |o--o{ Document : "duplicate_of"
    Invoice ||--o{ LineItem : "line_items"
    Invoice ||--o{ Correction : "corrections"
    Invoice |o--o{ ValidationIssue : "issues"
    auth_user ||--o{ CrossVerification : owns
    CrossVerification }o--|| Document : source_document
    CrossVerification }o--|| Document : target_document
    CrossVerification ||--o{ CrossVerificationItem : items
    CrossVerificationItem }o--o| Invoice : source_invoice
    CrossVerificationItem }o--o| Invoice : target_invoice

    Document {
        uuid id PK
        int owner_id FK
        uuid batch_id "one upload request"
        varchar original_name
        varchar file "storage path (uuid name)"
        varchar file_type "pdf|image|spreadsheet|csv"
        varchar mime_type
        bigint size_bytes
        char64 sha256 "duplicate detection"
        uuid duplicate_of_id FK
        varchar status "queued|parsing|extracting|validating|completed|needs_review|failed"
        smallint progress "0-100"
        int page_count
        int parsed_pages
        int ocr_page_count
        int sheet_count
        text error_message
        smallint attempts
        varchar task_id
        timestamptz started_at
        int processing_ms
        timestamptz processed_at
        timestamptz created_at
    }
    DocumentPage {
        bigint id PK
        uuid document_id FK
        int page_number "unique per document"
        varchar sheet_name
        varchar source "text_layer|ocr|sheet"
        text text
        jsonb table "columns + rows for sheets"
        float ocr_confidence
        tsvector search_vector "GIN"
    }
    ProcessingEvent {
        bigint id PK
        uuid document_id FK
        varchar stage
        varchar level "info|warning|error"
        varchar message
        jsonb details
        int duration_ms
        timestamptz created_at
    }
    Invoice {
        bigint id PK
        uuid document_id FK
        int sequence
        int page_start
        int page_end
        varchar invoice_number "nullable: not found"
        date invoice_date
        varchar supplier_name
        varchar customer_name
        numeric subtotal "18,4"
        numeric tax "18,4"
        numeric total "18,4"
        char3 currency "ISO 4217"
        jsonb field_confidence
        float overall_confidence
        jsonb raw_output "model output, for audit"
        text extraction_notes
        varchar method "llm|column_mapping|rules|manual"
        varchar model_name
        varchar prompt_version
        varchar review_status "pending|auto_approved|needs_review|approved|rejected"
        bool is_corrected
        vector768 embedding "HNSW cosine"
        tsvector search_vector "GIN"
    }
    LineItem {
        bigint id PK
        bigint invoice_id FK
        int position
        text description
        numeric quantity
        numeric unit_price
        numeric amount
    }
    Correction {
        bigint id PK
        bigint invoice_id FK
        varchar field
        jsonb old_value
        jsonb new_value
        varchar reason
        int corrected_by_id FK
        timestamptz created_at
    }
    ValidationIssue {
        bigint id PK
        uuid document_id FK
        bigint invoice_id FK "null = document level"
        varchar rule
        varchar severity "error|warning|info"
        varchar field
        varchar message
        jsonb details
        bool is_resolved
        int resolved_by_id FK
        timestamptz resolved_at
    }
    CrossVerification {
        bigint id PK
        int owner_id FK
        uuid source_document_id FK
        uuid target_document_id FK
        varchar status "pending|running|matched|mismatched|failed"
        numeric tolerance
        jsonb summary
        text error_message
        timestamptz completed_at
    }
    CrossVerificationItem {
        bigint id PK
        bigint verification_id FK
        varchar invoice_number
        bigint source_invoice_id FK
        bigint target_invoice_id FK
        varchar outcome "matched|mismatched|only_in_source|only_in_target"
        jsonb differences "[{field, source, target}]"
    }
```

## Design notes

* **NULL means "not in the document".** Extracted header fields are nullable rather than blank,
  so a missing value is never confused with an empty string. The evaluation checks that the
  system returns NULL whenever the source document has no value.
* **Money is `numeric(18,4)`**, never float, so validation arithmetic is exact. A tolerance of
  0.01, or 0.05% of the amount, absorbs per-line rounding.
* **Auditability.** `raw_output` keeps the untouched model output. `model_name` and
  `prompt_version` record what produced each invoice. Every human edit is a `Correction` row with
  the old and new value, and every pipeline step is a `ProcessingEvent` row.
* **Search indexes.** `DocumentPage.search_vector` and `Invoice.search_vector` are weighted
  `tsvector`s with GIN indexes, used by keyword search. `Invoice.embedding` is a 768-dimension
  Gemini embedding with an HNSW `vector_cosine_ops` index, used by semantic search.
* **Hot-path indexes.**
  * `(owner, status)` serves the document list and status polling.
  * `(owner, sha256)` serves duplicate-file checks.
  * `(document, is_resolved)` serves the open-issue counts.
  * `invoice_number` and `supplier_name` serve duplicate-invoice checks.
* **Ownership.** Every query is scoped to the authenticated user through `Document.owner`. A
  document's pages, invoices, issues and events are deleted with it (cascade).

Generated from the Django models. Regenerate the SQL with
`python manage.py sqlmigrate <app> <migration>`.
