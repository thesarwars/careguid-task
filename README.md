# CareGuide: AI-Powered Document Intelligence System

Upload invoices, receipts, scanned PDFs, photos, Excel and CSV files, and the system:

* reads digital text and OCRs scanned pages and images;
* extracts structured invoice data with Claude (number, date, supplier, customer, subtotal, tax,
  total, currency and line items), returning `null` instead of guessing;
* validates it (missing fields, bad numbers, totals and line items that don't add up, duplicates,
  low confidence) and flags records for manual review;
* lets reviewers compare each value with its source page, correct it (with an audit trail) and
  approve or reject it;
* cross-verifies documents against each other (PDF↔PDF and PDF↔Excel/CSV);
* makes everything searchable by keyword, by meaning, or both (hybrid).

| Part | Path | Stack |
|---|---|---|
| Backend API and workers | [`api/`](api) | Django 5.2, DRF, Celery and Redis, PostgreSQL 17 with pgvector, PyMuPDF, Tesseract with OpenCV, pandas |
| Frontend | [`web/`](web) | Next.js 16 (App Router, no `src/`), React 19, TypeScript, Tailwind 4, TanStack Query, zod |
| AI | | Anthropic `claude-sonnet-5-5` for extraction, Google `gemini-embedding-001` for semantic search |
| Evaluation | [`eval/`](eval) | Synthetic labeled dataset with ground-truth JSON, and a scorer that runs against the live API |

**Live demo:** https://cg-test.thesarwar.me (sign in as `demo` / `demo12345`) ·
**API docs:** https://cg-test.api.thesarwar.me (Swagger, generated with drf-spectacular)

| Document | What it covers |
|---|---|
| [App walkthrough by task](docs/walkthrough.md) | Screenshots of the working app, grouped by assignment task |
| [Manual testing guide](docs/testing-guide.md) | Step-by-step checks of every feature, using the files in `eval/dataset` |
| [Architecture](docs/architecture.md) | Component and pipeline diagrams, reliability choices, search, validation rules |
| [Database schema](docs/database-schema.md) | ER diagram, indexes and design notes |
| [Test results](docs/test-results.md) | 135 automated tests, 93% coverage |
| [Evaluation report](docs/eval-report.md) | Measured accuracy, speed and success/failure rates on a labeled dataset |
| [Deployment](docs/deployment.md) | Production setup: Docker Compose backend, pm2 frontend, nginx and certbot |
| [AI usage and prompts](docs/ai-disclosure.md) | AI-assisted development and the prompts the system sends |

## Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Git repository with the source code | this repository (`api/`, `web/`, `eval/`) |
| 2 | README and setup instructions | this file: [Docker](#quick-start-with-docker-whole-stack), [local](#local-development), [deployment](docs/deployment.md) |
| 3 | Architecture diagram and database schema | [architecture.md](docs/architecture.md), [database-schema.md](docs/database-schema.md) |
| 4 | Working backend API and frontend | [live demo](https://cg-test.thesarwar.me), [API](https://cg-test.api.thesarwar.me), [walkthrough](docs/walkthrough.md) |
| 5 | PDF, image, Excel and CSV processing pipelines | `api/documentsio` (parsing and OCR), `api/extractionio` (AI extraction), `api/validationio` (validation) |
| 6 | Automated tests and test results | `api/tests/`, [test-results.md](docs/test-results.md) |
| 7 | Evaluation report with measured metrics | [eval-report.md](docs/eval-report.md), `eval/` |
| 8 | Recorded walkthrough of the working application | recorded separately by the author |
| 9 | AI prompts and disclosure of AI-assisted development | [ai-disclosure.md](docs/ai-disclosure.md) |

---

## Quick start with Docker (whole stack)

```bash
cp api/.env.example api/.env          # add ANTHROPIC_API_KEY and GEMINI_API_KEY
docker compose --profile app up --build
```

Then open http://localhost:3000 and sign in as **demo / demo12345**. The API is at
http://localhost:8000/api/docs/ and the Django admin at http://localhost:8000/admin/.

The image already includes Tesseract, so OCR works with no extra setup. Without an
`ANTHROPIC_API_KEY`, extraction falls back to deterministic rules (every record goes to review).
Without a `GEMINI_API_KEY`, search falls back to keyword only.

## Local development

Requirements: Python 3.12, Node 22+, Docker (for Postgres and Redis), and Tesseract for OCR
(`brew install tesseract` or `apt install tesseract-ocr`).

```bash
# 1. infrastructure
docker compose up -d                       # postgres (pgvector) + redis

# 2. backend
cd api
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                       # add your keys
python manage.py migrate
python manage.py create_demo_user          # demo / demo12345
python manage.py runserver 8000

# 3. worker (second terminal, in api/)
celery -A master worker -Q default,processing,ai -c 4 -l info

# 4. frontend (third terminal)
cd web
npm install
npm run dev                                # http://localhost:3000
```

`web` reads `API_URL` (default `http://localhost:8000`). See [`web/env.ts`](web/env.ts).

### Environment variables (`api/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Claude extraction. Without it, the rule-based fallback is used. |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Extraction model |
| `LLM_EFFORT` / `LLM_CONCURRENCY` | `medium` / `4` | Effort level, and how many page windows are extracted in parallel per document |
| `GEMINI_API_KEY` | — | Embeddings for semantic and hybrid search |
| `EMBEDDING_DIMENSIONS` | `768` | Must match the pgvector column |
| `DATABASE_URL` / `REDIS_URL` | local docker | Connections |
| `TESSERACT_CMD` / `OCR_DPI` / `OCR_LANG` | `tesseract` / `300` / `eng` | OCR |
| `UPLOAD_MAX_FILE_MB` | `200` | Size limit per file (up to 50 files per request) |

## Tests and quality checks

```bash
cd api && pytest                 # 135 tests; the OCR tests are skipped when tesseract is missing
cd api && ruff check . ../eval
cd web && npx tsc --noEmit && npm run lint && npm run build
```

## Evaluation

```bash
api/.venv/bin/python eval/generate.py                         # rebuilds eval/dataset (seeded)
api/.venv/bin/python api/manage.py create_demo_user --username eval --password eval12345
api/.venv/bin/python eval/run_eval.py --reset                 # needs API + worker running
```

The dataset has 33 files and 49 ground-truth invoices:

* digital PDFs in three layouts, multi-invoice PDFs and a 60-line invoice spread over two pages;
* scanned PDFs at good, fair and poor quality, PNG and JPEG photos, and a multi-frame TIFF;
* a two-sheet XLSX with title rows, a legacy XLS, and two CSVs (comma, and semicolon with a BOM);
* planted errors (wrong total, wrong line maths, missing fields), a duplicate upload and five
  corrupted or empty files.

The runner uploads every file through the REST API and waits for the Celery pipeline. It then
scores field accuracy, invoice detection, line items, invented values, validation flags,
success and failure rates, and processing time. Results go to
[`docs/eval-report.md`](docs/eval-report.md) and `eval/results/latest.json`.

Latest run, against the production deployment with Claude and OCR enabled:

| Metric | Result |
|---|---|
| Valid files processed successfully | 100% (0% failure) |
| Corrupted files rejected or failed cleanly | 100% |
| Invoices detected | 100% recall, 100% precision |
| Header fields correct | 97.7% (100% on digital PDFs and spreadsheets); line items 96.1% |
| Values invented for fields absent from the document | 0 |
| Planted errors flagged for review | 100% |
| Processing time per document | 6.2 s median, 13.8 s p95 (spreadsheets about 2–5 s) |

Every OCR mistake was either a field left empty instead of guessed, or a misread that validation
sent to review. The one exception was a missing subtotal, which is an info-level issue.

## Features at a glance

| Requirement | Where |
|---|---|
| Multiple files (PDF, JPG, PNG, TIFF, XLSX, XLS, CSV) | `POST /api/v1/documents/` (multipart `files`, up to 50) · `web/features/upload` |
| Digital text and OCR, multi-page, multi-sheet, poor quality, corrupted files | `api/documentsio/django_rest/helpers/{pdf_parser,ocr,image_preprocess,image_parser,spreadsheet_parser,upload_validation}.py` |
| Background processing and progress | Celery queues `processing`, `ai` and `default`; `GET /documents/status/?ids=` · `web/features/upload/hooks/useUpload.ts` |
| AI extraction to JSON, no invented values | `api/extractionio/django_rest/helpers/{llm_client,prompts,schema,extract}.py` |
| Validation and the review queue | `api/validationio/django_rest/helpers/{rules,totals,duplicates,runner}.py` · `/review` |
| Corrections and reprocessing | `PATCH /invoices/{id}/`, `POST /invoices/{id}/approve|reject/`, `POST /documents/{id}/reprocess/`, `POST /documents/reprocess-failed/` |
| Keyword, semantic and hybrid search | `GET /api/v1/search/?q=&mode=` · `/search` |
| Cross-verification | `POST /api/v1/cross-verifications/` · `/cross-verify` |

---

## Project structure

### Backend: `api/`

The Django project is `master`, created with `django-admin startproject master .`. Each domain is
an app named `<name>io`, and every app follows the same layout:

```
api/
├── manage.py
├── master/                      # project: settings/{base,dev,prod,test}.py, urls.py, celery.py, wsgi/asgi
├── accountsio/                  # login / logout / me (token auth)
├── documentsio/                 # upload, parsing, OCR, pipeline status
├── extractionio/                # LLM / column-mapping / rule extraction, invoices, corrections
├── validationio/                # validation rules, review issues, cross-verification
├── searchio/                    # keyword, semantic and hybrid search, embeddings
├── tests/                       # pytest suites per app
├── Dockerfile
└── requirements*.txt

<app>io/
├── django_rest/
│   ├── helpers/                 # business logic, one module per concern
│   │   ├── __init__.py
│   │   └── <concern>.py         # e.g. pdf_parser.py, ocr.py, pipeline.py
│   ├── serializers/
│   │   ├── __init__.py
│   │   └── <resource>.py        # e.g. document.py
│   ├── urls/
│   │   ├── __init__.py
│   │   └── <resource>.py
│   └── views/
│       ├── __init__.py
│       └── <resource>.py
├── management/commands/
├── migrations/
├── __init__.py
├── admin.py
├── apps.py
├── choices.py                   # TextChoices enums
├── models.py
└── tasks.py                     # Celery tasks
```

### Frontend: `web/`

App Router with no `src/` folder. `app/` is a thin routing layer. Domain code lives in
`features/<domain>`, and all HTTP calls go through `services/`.

```
web/
├── app/                         # routing only
│   ├── (auth)/
│   │   ├── layout.tsx
│   │   └── login/page.tsx
│   ├── (dashboard)/
│   │   ├── layout.tsx           # sidebar + navbar
│   │   ├── upload/page.tsx
│   │   ├── documents/page.tsx
│   │   ├── documents/[id]/page.tsx
│   │   ├── review/page.tsx
│   │   ├── search/page.tsx
│   │   └── cross-verify/page.tsx
│   ├── api/                     # route handlers
│   │   ├── backend/[...path]/route.ts   # BFF proxy to Django (adds token from httpOnly cookie)
│   │   └── session/expired/route.ts
│   ├── layout.tsx
│   └── page.tsx
├── features/                    # one folder per domain
│   ├── auth/         {components, actions, hooks, schemas, types}
│   ├── upload/       {components, hooks, types}
│   ├── documents/    {components, hooks, schemas, utils}
│   ├── validation/   {components, hooks}
│   ├── search/       {components, hooks}
│   └── cross-verify/ {components, hooks}
├── components/
│   ├── ui/                      # button, input, card, badge, table, progress, pagination, feedback
│   └── layout/                  # Providers, Sidebar, Navbar, PageHeader
├── lib/                         # api-client.ts, session.ts (server-only), query-client.ts, utils.ts
├── services/                    # data-access layer: auth, document, extraction, validation, search
├── hooks/                       # shared hooks (useDebounce)
├── types/                       # API types shared across features
├── env.ts                       # typed environment variables (@t3-oss/env-nextjs + zod)
├── proxy.ts                     # route guard (Next 16's replacement for middleware.ts)
└── next.config.ts
```

### Repository root

```
.
├── api/                Django backend
├── web/                Next.js frontend
├── eval/               generate.py, run_eval.py, dataset/ (files + labels.json), results/
├── docs/               architecture.md, database-schema.md, eval-report.md, ai-disclosure.md
└── docker-compose.yml  postgres + redis, plus the api / worker / web services (profile "app")
```

## Security notes

* The API token never reaches browser JavaScript. It is kept in an httpOnly, SameSite=Lax cookie,
  and the BFF route attaches it on the server side.
* Uploads are checked by content (magic bytes), not by extension. Files are stored under random
  names, size limits are enforced, image decompression bombs are guarded against, and the upload
  endpoint has its own rate limit.
* Every query is scoped to the owning user. The BFF proxy rejects path traversal.
* API keys are read only from the environment. `.env` files are git-ignored and excluded from
  Docker images.
