# App walkthrough by task

Live demo: https://cg-test.thesarwar.me (`demo` / `demo12345`) · API docs: https://cg-test.api.thesarwar.me

Each section maps to a task in the brief and shows the feature working in the app. To check it
yourself, follow the [testing guide](testing-guide.md).

---

## Task 1: Document Processing

![Upload page](snapshots/upload-docs.png)
Several files are dropped in at once (PDF, scanned PDF, PNG, TIFF, XLSX, XLS, CSV). Each one is
processed in the background, with a status label and a progress bar per file.

![Files uploading and queued](snapshots/uploading-files.png)
Files upload in parallel with real upload progress, then move through Queued → Parsing / OCR →
AI extraction → Validating.

![Files being parsed automatically](snapshots/auto-parsing-files.png)
Spreadsheets and digital PDFs finish in seconds. Scans and images (`fax_batch.tiff`,
`photo_good.png`, `scanned_good.pdf`) take longer because they go through OCR.

![Corrupted files rejected with reasons](snapshots/upload-failed-with-reasons.png)
Corrupted or empty files are rejected at upload with a readable reason. A PDF that breaks partway
through parsing is marked **Failed** without affecting the other files.

## Task 2: AI Information Extraction

<!-- add: snapshots/document-detail.png (extracted fields next to the source page) -->
The eight header fields and the line items are extracted to JSON with a confidence score per
field. A value that isn't printed in the document shows "not found" and is never guessed.

## Task 3: Data Validation

<!-- add: snapshots/validation-issues.png (bad_total.pdf with the total-mismatch issue) -->
<!-- add: snapshots/review-queue.png -->
Rules flag missing fields, bad numbers, totals that don't add up (subtotal + tax ≠ total, line
items ≠ subtotal, qty × price ≠ amount) and duplicate invoices or files. Flagged invoices go to
the review queue.

## Task 4: Backend API

<!-- add: snapshots/swagger.png (https://cg-test.api.thesarwar.me) -->
The REST API covers uploads, status, results, search, corrections and reprocessing of failed
jobs. OCR and AI work runs in Celery workers, and the interactive docs open at the API's root URL.

## Task 5: Database and Search

<!-- add: snapshots/search.png (hybrid search with highlighted snippets) -->
Keyword search uses Postgres full-text search; semantic search uses pgvector with Gemini
embeddings. Hybrid mode combines both, and the same filters apply in every mode.

## Task 6: Frontend

<!-- add: snapshots/correction.png (Correct → Save & re-validate, correction history) -->
<!-- add: snapshots/cross-verify.png -->
In the Next.js app you can upload, track progress, inspect results next to the source page, fix
validation errors, correct values (with an audit trail), search, and cross-verify documents
(PDF↔PDF and PDF↔Excel).

## Task 7: Testing and Evaluation

There are 135 automated tests with 93% coverage ([test results](test-results.md)). The labeled
evaluation of 33 files reports measured accuracy, speed and success/failure rates
([evaluation report](eval-report.md)).
