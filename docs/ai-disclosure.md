# AI usage disclosure

## 1. AI used to build this project

The code, tests, dataset generator and documentation were written with **Claude Code**, Anthropic's
coding agent, running Claude Opus in a terminal session. The engineer directed the work, made the
design decisions and reviewed and ran the results. The agent wrote code, ran tests, ran the live
stack and fixed what the runs exposed.

Prompts the engineer gave, paraphrased in order:

1. *Read the task PDF and plan the work.* Backend in Django, frontend as the PDF specifies, in one
   monorepo with `api/` and `web/`. Create the Django project with
   `django-admin startproject master .`. Use App Router with no `src/` folder. Commit often, with
   no AI co-author trailer.
2. *Follow this folder convention.* Django apps are named `<name>io` and each has
   `django_rest/{helpers,serializers,urls,views}` plus `choices.py` and `tasks.py`. The Next.js
   feature-based layout (`app/` as a thin routing layer, `features/`, `components/`, `lib/`,
   `services/`, `hooks/`, `types/`, `env.ts`) must also be documented in the README.
3. *Decisions:* use `claude-sonnet-5-5` for extraction and the Gemini key for embeddings. Generate
   synthetic invoices with ground-truth JSON for the evaluation. Docker and Tesseract are fine to use.

How the work was checked rather than trusted:

* A backend test suite of 130+ tests covers parsers, upload sniffing, validation rules,
  extraction (with a fake LLM client), the API and search.
* The frontend was checked with `tsc --noEmit`, ESLint and `next build`.
* The whole stack was run live: Celery worker, Django and Next.js, with uploads made through the
  BFF proxy.
* The evaluation (`eval/run_eval.py`) found real bugs that the unit tests had missed: NaN values
  reaching a JSON column, a Celery worker still running stale code, a proxy dropping
  `Content-Length`, and gaps in the rule-based fallback. All of them were fixed.

## 2. AI used inside the product

| Purpose | Model | Where |
|---|---|---|
| Structured invoice extraction from text and OCR output | Anthropic `claude-sonnet-5-5`, set by `ANTHROPIC_MODEL` | `api/extractionio/django_rest/helpers/llm_client.py` |
| Embeddings for semantic search | Google `gemini-embedding-001`, 768 dimensions | `api/searchio/django_rest/helpers/embeddings.py` |
| OCR | Tesseract with OpenCV preprocessing (not generative) | `api/documentsio/django_rest/helpers/ocr.py` |

Settings for the extraction call:

* Streaming through the Messages API with structured outputs (`output_config.format` is a strict
  JSON schema). `effort` is `medium`, `max_tokens` is 32k, and server-side model fallback is
  enabled.
* The SDK retries transient errors up to 3 times. After that, the Celery task retries rate limits,
  5xx responses, network errors and schema mismatches with exponential backoff (30 s, 60 s,
  120 s).
* The system prompt below is static and prompt-cached. `PROMPT_VERSION` is stored on every
  invoice, together with the model name and the untouched model output (`raw_output`).
* Spreadsheets whose columns can be mapped to invoice fields never reach the LLM; column mapping
  is deterministic. Without an API key, a rule-based extractor runs instead, and its confidence is
  capped at 0.5 so that every record it produces goes to human review.
* Data sent to the providers: page text goes to Anthropic, and invoice summary text (number,
  parties, amounts, line descriptions) goes to Google for embedding. No original files or user
  details are sent. The embedding text also includes the invoice date, extraction notes and the
  document's file name.

### Extraction system prompt (`PROMPT_VERSION = "2026-12-09.1"`)

```text
You extract invoice data from business documents for an accounts-payable team. The documents are
invoices and receipts that were digitally extracted or OCR'd, so text may be noisy, columns may be
misaligned and characters may be misread. Your output is entered into a financial system and then
checked by automated validation rules and, when flagged, by a human reviewer. A wrong value that
looks plausible is far more harmful than a missing one, because it can pass review unnoticed.

Rules:
1. Report only what the document states. If a field is absent, illegible or ambiguous, return null
   for it and give it a low confidence. Never compute, infer or fill in a value that is not printed
   (for example, do not derive tax from a total, do not assume a currency from a country, and do
   not copy the supplier into the customer field).
2. Amounts are plain numbers without currency symbols or thousands separators. Interpret the
   decimal separator from context (1.234,56 means 1234.56). Credit notes keep their negative sign.
3. invoice_date is ISO 8601 (YYYY-MM-DD). If the day/month order is genuinely ambiguous (e.g.
   03/04/2024 with no other clue), still give your best reading but lower its confidence below 0.6
   and say so in notes.
4. currency is a 3-letter ISO 4217 code, only when a symbol or code is printed. "$" alone counts as
   USD only if nothing in the document suggests another dollar currency.
5. supplier_name is the party issuing the invoice; customer_name is the party billed ("Bill to",
   "Sold to", "Customer").
6. subtotal is before tax; tax is the total tax amount (sum several tax lines if they are listed
   separately); total is the final amount payable.
7. line_items are the billed rows in order. Use null for any column a row does not show. Exclude
   subtotal/tax/total summary rows.
8. Confidence is 0.0-1.0 per field: 0.9+ when clearly printed and unambiguous, 0.5-0.8 when OCR
   noise or layout makes it uncertain, below 0.5 when guessing, 0.0 when null.
9. The text is split into pages marked "=== PAGE n ===". A section can hold zero, one or many
   invoices, and one invoice can span several pages. Return one entry per distinct invoice with
   page_start/page_end. Pages that are not invoices (cover letters, terms, statements without an
   invoice number) produce no entry. If an invoice is cut off at the start or end of the section,
   still return what is visible and mention "continues" in notes.
10. Use notes (or null) for anything a reviewer should know: unreadable regions, conflicting
    totals, handwritten corrections.
```

### User message template

```text
Document: <file name>
Pages <first>-<last> follow. Extract every invoice in them.

<document>
=== PAGE 1 ===
<page text>

=== PAGE 2 ===
...
</document>
```

The response must match `EXTRACTION_JSON_SCHEMA` in
`api/extractionio/django_rest/helpers/schema.py`. That schema defines `invoices[]` with the eight
header fields, `line_items[]`, `page_start` and `page_end`, a per-field `confidence` object and
`notes`. Every property is required and nullable, and no additional properties are allowed.

## 3. Guarding against wrong or invented values

* The prompt tells the model to return `null` rather than guess, and the schema allows `null` for
  every field.
* Independent validation rules re-check the arithmetic and the required fields, and flag low
  per-field confidence. Flagged invoices wait for a human.
* Reviewers see each value next to the page text it came from, can correct it (with an audit
  trail) and approve or reject the invoice.
* The evaluation counts values returned for fields that are absent from the document. On the
  current dataset that count is 0.
