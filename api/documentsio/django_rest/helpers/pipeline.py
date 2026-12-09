"""Database side of the parsing stage (kept out of tasks.py so it is unit-testable)."""

import time
from collections.abc import Iterable

from django.contrib.postgres.search import SearchVector
from django.db import transaction
from django.db.models import F
from django.db.models.functions import Least
from django.utils import timezone

from documentsio.choices import DocumentStatus, EventLevel, FileType, PageSource, ProcessingStage
from documentsio.models import Document, DocumentPage

from .events import log_event
from .image_parser import frame_count
from .pdf_parser import page_count
from .types import ParsedPage

PARSE_PROGRESS_SHARE = 50  # parsing = 0..50 %, extraction/validation = 50..100 %
BULK_SIZE = 25


def set_status(document_id, status: DocumentStatus, **fields) -> None:
    Document.objects.filter(pk=document_id).update(status=status, updated_at=timezone.now(), **fields)


def reset_for_processing(document: Document) -> None:
    """Remove derived data so (re)processing always starts clean."""
    with transaction.atomic():
        document.pages.all().delete()
        document.invoices.all().delete()
        document.validation_issues.all().delete()
        Document.objects.filter(pk=document.pk).update(
            status=DocumentStatus.PARSING,
            progress=0,
            parsed_pages=0,
            ocr_page_count=0,
            error_message="",
            attempts=F("attempts") + 1,
            processed_at=None,
            processing_ms=None,
            started_at=timezone.now(),
            updated_at=timezone.now(),
        )
    document.refresh_from_db()


def count_units(document: Document) -> int:
    if document.file_type == FileType.PDF:
        return page_count(document.file.path)
    if document.file_type == FileType.IMAGE:
        return frame_count(document.file.path)
    return 0  # spreadsheets: known after reading


def store_pages(document_id, pages: Iterable[ParsedPage], total: int | None) -> dict:
    """Persist parsed pages in small batches and advance progress as we go."""
    stats = {"pages": 0, "ocr_pages": 0, "warnings": []}
    batch: list[DocumentPage] = []

    def flush():
        if not batch:
            return
        DocumentPage.objects.bulk_create(batch)
        ocr = sum(1 for p in batch if p.source == PageSource.OCR)
        update = {"parsed_pages": F("parsed_pages") + len(batch), "ocr_page_count": F("ocr_page_count") + ocr}
        if total:
            update["progress"] = Least(
                (F("parsed_pages") + len(batch)) * PARSE_PROGRESS_SHARE / total, PARSE_PROGRESS_SHARE
            )
        Document.objects.filter(pk=document_id).update(**update)
        batch.clear()

    for page in pages:
        batch.append(
            DocumentPage(
                document_id=document_id,
                page_number=page.page_number,
                sheet_name=page.sheet_name,
                source=page.source,
                text=page.text,
                table=page.table,
                ocr_confidence=page.ocr_confidence,
            )
        )
        stats["pages"] += 1
        stats["ocr_pages"] += page.source == PageSource.OCR
        stats["warnings"] += [f"page {page.page_number}: {w}" for w in page.warnings]
        if len(batch) >= BULK_SIZE:
            flush()
    flush()
    return stats


def finish_parsing(document_id, started: float) -> Document:
    DocumentPage.objects.filter(document_id=document_id).update(
        search_vector=SearchVector("text", config="english")
    )
    document = Document.objects.get(pk=document_id)
    document.page_count = document.pages.count()
    document.sheet_count = document.pages.filter(source=PageSource.SHEET).count()
    document.progress = PARSE_PROGRESS_SHARE
    document.save(update_fields=["page_count", "sheet_count", "progress", "updated_at"])
    elapsed = int((time.time() - started) * 1000) if started else None
    log_event(
        document,
        ProcessingStage.PARSING,
        f"Parsed {document.page_count} page(s), {document.ocr_page_count} via OCR",
        details={"ocr_pages": document.ocr_page_count, "sheets": document.sheet_count},
        duration_ms=elapsed,
    )
    low_quality = document.pages.filter(source=PageSource.OCR, ocr_confidence__lt=60).count()
    if low_quality:
        log_event(
            document, ProcessingStage.OCR, f"{low_quality} page(s) have low OCR confidence", EventLevel.WARNING
        )
    return document


def fail(document_id, stage: ProcessingStage, message: str, details: dict | None = None) -> None:
    set_status(document_id, DocumentStatus.FAILED, error_message=message, processed_at=timezone.now())
    log_event(document_id, stage, message, EventLevel.ERROR, details)
