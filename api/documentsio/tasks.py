"""Celery tasks for the parsing stage. Large PDFs are split into page chunks parsed in parallel."""

import logging
import time

from celery import chord, shared_task
from celery.exceptions import SoftTimeLimitExceeded

from .choices import DocumentStatus, FileType, ProcessingStage
from .django_rest.helpers.errors import DocumentProcessingError
from .django_rest.helpers.events import log_event
from .django_rest.helpers.parsing import parse_file
from .django_rest.helpers.pdf_parser import parse_pdf
from .django_rest.helpers.pipeline import (
    count_units,
    fail,
    finish_parsing,
    reset_for_processing,
    set_status,
    store_pages,
)
from .models import Document

logger = logging.getLogger(__name__)

PDF_CHUNK_PAGES = 25
MAX_RETRIES = 2


@shared_task(bind=True, max_retries=MAX_RETRIES, name="documentsio.tasks.process_document")
def process_document(self, document_id: str) -> None:
    document = Document.objects.filter(pk=document_id).first()
    if document is None:
        logger.warning("process_document: %s no longer exists", document_id)
        return
    reset_for_processing(document)
    started = time.time()
    log_event(document, ProcessingStage.PARSING, f"Processing started (attempt {document.attempts})")
    path = document.file.path
    try:
        total = count_units(document)
        if document.file_type == FileType.PDF and total > PDF_CHUNK_PAGES:
            chunks = [
                parse_pdf_chunk.s(document_id, start, min(start + PDF_CHUNK_PAGES - 1, total), total)
                for start in range(1, total + 1, PDF_CHUNK_PAGES)
            ]
            log_event(document, ProcessingStage.PARSING, f"Split {total} pages into {len(chunks)} chunks")
            chord(chunks)(finalize_parsing.s(document_id, started))
            return
        store_pages(document_id, parse_file(path, document.file_type), total or None)
    except DocumentProcessingError as exc:
        fail(document_id, ProcessingStage.PARSING, str(exc), {"error": type(exc).__name__})
        return
    except SoftTimeLimitExceeded:
        fail(document_id, ProcessingStage.PARSING, "Processing timed out.")
        return
    except Exception as exc:  # unexpected: retry with back-off, then give up
        logger.exception("process_document %s failed", document_id)
        if self.request.retries < MAX_RETRIES:
            raise self.retry(exc=exc, countdown=10 * 2**self.request.retries) from exc
        fail(document_id, ProcessingStage.PARSING, "Unexpected error while processing the file.",
             {"error": type(exc).__name__})
        return
    finalize_parsing(None, document_id, started)


@shared_task(name="documentsio.tasks.parse_pdf_chunk")
def parse_pdf_chunk(document_id: str, start: int, end: int, total: int) -> dict:
    try:
        path = Document.objects.only("file").get(pk=document_id).file.path
        stats = store_pages(document_id, parse_pdf(path, start, end), total)
        return {"start": start, "end": end, "pages": stats["pages"]}
    except Exception as exc:  # reported to the chord callback instead of breaking the chord
        logger.exception("chunk %s-%s of %s failed", start, end, document_id)
        message = str(exc) if isinstance(exc, DocumentProcessingError) else "Unexpected error"
        return {"start": start, "end": end, "error": f"pages {start}-{end}: {message}"}


@shared_task(name="documentsio.tasks.finalize_parsing")
def finalize_parsing(chunk_results: list | None, document_id: str, started: float) -> None:
    errors = [r["error"] for r in (chunk_results or []) if r and r.get("error")]
    if errors:
        fail(document_id, ProcessingStage.PARSING, "; ".join(errors)[:500], {"chunks": chunk_results})
        return
    document = finish_parsing(document_id, started)
    if not document.pages.exclude(text="").exists():
        fail(document_id, ProcessingStage.PARSING, "No readable text was found in the document.")
        return
    set_status(document_id, DocumentStatus.EXTRACTING)
    from extractionio.tasks import extract_document

    extract_document.delay(document_id)
