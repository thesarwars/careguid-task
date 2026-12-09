"""Extraction orchestrator: spreadsheets -> column mapping, text -> Claude (or rules fallback)."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from django.conf import settings

from documentsio.models import Document
from extractionio.choices import ExtractionMethod

from .column_mapper import extract_from_table
from .errors import ExtractionError
from .invoice_splitter import build_windows, looks_like_invoice_start, merge_split_invoices
from .llm_client import LLMResult, extract_with_claude, llm_available
from .rule_based import extract_with_rules
from .schema import ExtractedInvoice

logger = logging.getLogger(__name__)


@dataclass
class ExtractedRecord:
    invoice: ExtractedInvoice
    method: ExtractionMethod
    model_name: str = ""


@dataclass
class ExtractionRun:
    records: list[ExtractedRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0


def _segments_for_rules(pages: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    segments: list[list[tuple[int, str]]] = []
    for page in pages:
        if not segments or looks_like_invoice_start(page[1]):
            segments.append([page])
        else:
            segments[-1].append(page)
    return segments


def _run_llm(windows, document_name: str, run: ExtractionRun) -> list[ExtractedRecord]:
    records: list[ExtractedRecord] = []
    failures: list[ExtractionError] = []

    def call(window):
        try:
            return extract_with_claude(window, document_name)
        except ExtractionError as exc:
            return exc

    workers = max(1, min(settings.LLM_CONCURRENCY, len(windows)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for window, outcome in zip(windows, pool.map(call, windows), strict=True):
            span = f"pages {window[0][0]}-{window[-1][0]}"
            if isinstance(outcome, ExtractionError):
                failures.append(outcome)
                run.warnings.append(f"{span}: {outcome}")
                continue
            result: LLMResult = outcome
            run.llm_calls += 1
            run.input_tokens += result.input_tokens
            run.output_tokens += result.output_tokens
            run.cache_read_tokens += result.cache_read_tokens
            if result.fell_back:
                run.warnings.append(f"{span}: served by fallback model {result.model}")
            for inv in result.response.invoices:
                # keep page bounds inside the window the model actually saw
                lo, hi = window[0][0], window[-1][0]
                inv.page_start = min(max(inv.page_start or lo, lo), hi)
                inv.page_end = min(max(inv.page_end or inv.page_start, inv.page_start), hi)
                records.append(ExtractedRecord(inv, ExtractionMethod.LLM, result.model))
    if failures and len(failures) == len(windows):
        raise ExtractionError(str(failures[0]), retryable=any(f.retryable for f in failures))
    return records


def extract_document_invoices(document: Document) -> ExtractionRun:
    run = ExtractionRun()
    text_pages: list[tuple[int, str]] = []
    for number, text, table in document.pages.order_by("page_number").values_list(
        "page_number", "text", "table"
    ):
        if table and table.get("rows"):
            mapped = extract_from_table(table, number)
            if mapped is not None:
                run.records += [ExtractedRecord(i, ExtractionMethod.COLUMN_MAPPING) for i in mapped.invoices]
                continue
        if text and text.strip():
            text_pages.append((number, text))

    if text_pages:
        if llm_available():
            windows = build_windows(text_pages, settings.LLM_WINDOW_CHARS, settings.LLM_WINDOW_MAX_PAGES)
            llm_records = _run_llm(windows, document.original_name, run)
            merged = merge_split_invoices(sorted((r.invoice for r in llm_records), key=lambda i: i.page_start or 0))
            model = llm_records[0].model_name if llm_records else settings.ANTHROPIC_MODEL
            run.records += [ExtractedRecord(i, ExtractionMethod.LLM, model) for i in merged]
        else:
            run.warnings.append("No LLM configured: used rule-based extraction.")
            for segment in _segments_for_rules(text_pages):
                run.records += [ExtractedRecord(i, ExtractionMethod.RULES) for i in extract_with_rules(segment).invoices]

    run.records.sort(key=lambda r: (r.invoice.page_start or 0))
    return run
