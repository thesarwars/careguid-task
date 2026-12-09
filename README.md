# CareGuide — AI-Powered Document Intelligence System

Upload invoices, receipts, scanned PDFs, images, Excel and CSV files; the system extracts text
(digital + OCR), pulls structured invoice data with an LLM, validates it, flags records for manual
review, cross-verifies documents and makes everything searchable (keyword + semantic).

| Part | Path | Stack |
|---|---|---|
| Backend API | [`api/`](api) | Django, DRF, Celery, Redis, PostgreSQL + pgvector |
| Frontend | [`web/`](web) | Next.js (App Router), TypeScript, Tailwind |

> Setup instructions, architecture, schema and evaluation results are added as the project progresses.
