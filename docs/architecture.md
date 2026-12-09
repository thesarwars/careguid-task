# Architecture

## Components

```mermaid
flowchart LR
    subgraph Browser
        UI["Next.js UI<br/>upload · documents · review · search · cross-verify"]
    end

    subgraph Web["web/ (Next.js 16, App Router)"]
        PROXY["proxy.ts<br/>route guard"]
        BFF["app/api/backend/[...path]<br/>BFF proxy, adds DRF token<br/>from httpOnly cookie"]
        SA["Server actions<br/>login / logout"]
    end

    subgraph API["api/ (Django + DRF)"]
        REST["REST API /api/v1<br/>documents · invoices · issues<br/>search · cross-verifications"]
        ADMIN["Django admin · Swagger /api/docs"]
    end

    subgraph Workers["Celery workers"]
        QP["queue: processing<br/>parse · OCR · split"]
        QA["queue: ai<br/>extract · validate · embed"]
        QD["queue: default<br/>cross-verification"]
    end

    PG[("PostgreSQL 17<br/>+ pgvector<br/>FTS (GIN) + HNSW")]
    REDIS[("Redis<br/>broker + results")]
    FS[("Media storage<br/>original files")]
    CLAUDE["Anthropic API<br/>claude-sonnet-5-5"]
    GEMINI["Gemini API<br/>gemini-embedding-001"]
    TESS["Tesseract + OpenCV"]

    UI --> PROXY --> BFF --> REST
    UI --> SA --> REST
    REST --> PG
    REST --> FS
    REST -- enqueue --> REDIS
    REDIS --> QP & QA & QD
    QP --> FS
    QP --> TESS
    QP --> PG
    QA --> CLAUDE
    QA --> GEMINI
    QA --> PG
    QD --> PG
    REST -- query embedding --> GEMINI
```

The browser never talks to Django directly and never sees the API token. Next.js keeps the token
in an httpOnly cookie, and `app/api/backend/[...path]` forwards each request with an
`Authorization: Token …` header. Request bodies are streamed, so uploads of up to 200 MB pass
through without being buffered.

## Processing pipeline

```mermaid
sequenceDiagram
    autonumber
    participant U as Web UI
    participant A as Django API
    participant P as Worker (processing)
    participant X as Worker (ai)
    participant L as Claude
    participant E as Gemini
    participant DB as Postgres

    U->>A: POST /documents/ (multipart, many files)
    A->>A: sniff magic bytes, size/type checks, sha256 duplicate check
    A->>DB: Document(status=queued) per accepted file
    A-->>U: 201 {accepted[], rejected[]}
    A->>P: process_document (after commit)
    P->>DB: status=parsing
    alt PDF > 25 pages
        P->>P: chord of parse_pdf_chunk tasks (parallel)
    end
    P->>P: text layer per page → OCR fallback (OpenCV clean-up, deskew, Tesseract)
    P->>P: images: per frame OCR · spreadsheets: every sheet → table + text
    P->>DB: DocumentPage rows (+ tsvector), progress up to 50%
    P->>X: extract_document
    X->>DB: status=extracting
    alt sheet columns map to invoice fields
        X->>X: deterministic column mapping (no LLM)
    else text
        X->>L: windows of ≤12 pages / 40k chars, in parallel<br/>JSON-schema structured output
        L-->>X: invoices[] with per-field confidence
        X->>X: merge invoices split across windows
    end
    X->>DB: Invoice + LineItem rows
    X->>DB: status=validating, run rules → ValidationIssue rows
    X->>E: embed invoices (768-d) → pgvector
    X->>DB: status = completed | needs_review | failed, processing_ms
    loop every 1.5–2 s until terminal
        U->>A: GET /documents/status/?ids=…
    end
```

### Reliability choices

| Concern | How it is handled |
|---|---|
| Large files | Uploads stream to disk; PDFs over 25 pages are split into parallel chunk tasks, and pages are bulk-inserted 25 at a time. |
| Scanned pages and poor image quality | OCR runs per page only when the text layer is empty or the page is mostly image. OpenCV converts to grayscale, upscales, denoises, deskews and applies CLAHE. When confidence is still low, a second, harder pass uses non-local-means denoising and an adaptive threshold. Mean OCR confidence is stored and shown to reviewers. |
| CPU contention between OCR jobs | Each Tesseract process is limited to one OpenMP thread (`OMP_THREAD_LIMIT=1`), and parallelism comes from the Celery worker processes. Four concurrent pages went from 402 s to 2.8 s on a 4-core server. |
| Corrupted, encrypted or empty files | Bad files are rejected at upload by magic-byte sniffing and an extension/content check. A file that fails while parsing is marked `failed` with a readable reason. Nothing crashes the worker. |
| LLM outages and rate limits | The SDK uses typed errors. Rate limits, overload and timeouts are retried with exponential backoff (`acks_late`, max 3). Server-side model fallback is enabled. A refusal or `max_tokens` stop becomes a clear extraction error. |
| No LLM key | A rule-based extractor takes over. Its confidence is capped at 0.5, so every record it produces goes to review. |
| Hallucinated values | The prompt asks for `null` rather than a guess, and the output must match a strict JSON schema. Validation re-checks the arithmetic, and the evaluation counts invented values (currently 0). |
| Reprocessing | `POST /documents/{id}/reprocess/` and `/documents/reprocess-failed/` reset a document and enqueue it again. Retries are idempotent because old pages, invoices and issues are replaced. |
| Corrections | Each edit writes an audit row (`Correction`), sets that field's confidence to 1.0, re-runs validation and re-embeds the invoice. |

## Search

* **Keyword**: Postgres full-text search over weighted invoice `tsvector`s (invoice number and
  supplier A, customer B, extraction notes D) and over the raw text of every page, using `websearch_to_tsquery` (quotes, `OR`, `-`),
  `ts_rank` ordering and `ts_headline` snippets.
* **Semantic**: the query is embedded with Gemini (`RETRIEVAL_QUERY`). Results come from a cosine
  search over an HNSW index of the invoice embeddings (`RETRIEVAL_DOCUMENT`). Hits are kept only if
  they score at least 0.45 and are within 0.08 of the best hit, so unrelated invoices are not padded
  in.
* **Hybrid** (default): keyword and semantic results are combined with reciprocal rank fusion. If
  semantic search is unavailable, search falls back to keyword only and the response says so.
* Filters such as supplier, currency, date range, amount range, review status and file type apply
  in every mode.

## Validation rules

| Rule | Severity | Check |
|---|---|---|
| `missing_field` | error / warning / info | Missing invoice number, date, supplier or total is an error. Missing currency or customer is a warning. Missing subtotal or tax is info only. |
| `invalid_number` / `negative_amount` | error / warning | Amounts must be numbers, tax and subtotal cannot exceed the total, and a zero total is flagged. Negative amounts are allowed only on credit notes (negative total). |
| `invalid_date` | error / warning | The date must parse, must not be before 2000, and must not be more than 30 days in the future. |
| `invalid_currency` | warning | The currency must be an ISO 4217 code. |
| `total_mismatch` | error | subtotal + tax must equal total (tolerance of 0.01 or 0.05%). |
| `line_items_mismatch` | warning | The line items must add up to the subtotal (or to the total when there is no subtotal). |
| `line_item_math` | warning | Quantity × unit price must equal the line amount. |
| `duplicate_invoice` | warning | Same invoice number and supplier (or the same total when there is no supplier) as another invoice of the same owner. |
| `duplicate_file` | warning | Identical bytes (sha256) were uploaded before. |
| `low_confidence` | warning | A field's confidence is below 0.6. |
| `low_ocr_quality` / `no_invoice_found` | warning / error | Applied at the document level. |

An invoice with an open error or warning goes to `needs_review`; otherwise it is `auto_approved`.
A document is `needs_review` while any of its invoices, or any document-level check, still needs
attention. Once a reviewer corrects, approves, rejects or resolves those items, it becomes
`completed`.
