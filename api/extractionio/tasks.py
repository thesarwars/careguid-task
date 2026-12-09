"""AI extraction -> validation -> embedding stage (runs after parsing)."""

import logging
import time

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.utils import timezone

from documentsio.choices import DocumentStatus, EventLevel, ProcessingStage
from documentsio.django_rest.helpers.events import log_event
from documentsio.django_rest.helpers.pipeline import fail, set_status
from documentsio.models import Document
from searchio.django_rest.helpers.embeddings import embed_invoices, embeddings_available
from validationio.django_rest.helpers.runner import validate_document

from .django_rest.helpers.errors import ExtractionError
from .django_rest.helpers.extract import extract_document_invoices
from .django_rest.helpers.persist import save_invoices

logger = logging.getLogger(__name__)
MAX_RETRIES = 3


def _ms(since: float) -> int:
    return int((time.monotonic() - since) * 1000)


@shared_task(bind=True, max_retries=MAX_RETRIES, name="extractionio.tasks.extract_document")
def extract_document(self, document_id: str) -> None:
    document = Document.objects.filter(pk=document_id).first()
    if document is None:
        return
    set_status(document_id, DocumentStatus.EXTRACTING, progress=55)

    started = time.monotonic()
    try:
        run = extract_document_invoices(document)
    except ExtractionError as exc:
        if exc.retryable and self.request.retries < MAX_RETRIES:
            log_event(document, ProcessingStage.EXTRACTION, f"{exc} Retrying.", EventLevel.WARNING)
            raise self.retry(exc=exc, countdown=30 * 2**self.request.retries) from exc
        fail(document_id, ProcessingStage.EXTRACTION, str(exc))
        return
    except SoftTimeLimitExceeded:
        fail(document_id, ProcessingStage.EXTRACTION, "Extraction timed out.")
        return
    except Exception as exc:
        logger.exception("extraction failed for %s", document_id)
        if self.request.retries < MAX_RETRIES:
            raise self.retry(exc=exc, countdown=30) from exc
        fail(document_id, ProcessingStage.EXTRACTION, "Unexpected error during extraction.",
             {"error": type(exc).__name__})
        return

    invoices = save_invoices(document, run)
    methods = sorted({r.method for r in run.records})
    log_event(
        document, ProcessingStage.EXTRACTION,
        f"Extracted {len(invoices)} invoice(s) via {', '.join(methods) or 'none'}",
        details={"llm_calls": run.llm_calls, "input_tokens": run.input_tokens,
                 "output_tokens": run.output_tokens, "cache_read_tokens": run.cache_read_tokens,
                 "warnings": run.warnings[:50]},
        duration_ms=_ms(started),
    )
    for warning in run.warnings[:20]:
        log_event(document, ProcessingStage.EXTRACTION, warning, EventLevel.WARNING)

    set_status(document_id, DocumentStatus.VALIDATING, progress=80)
    started = time.monotonic()
    final_status = validate_document(document)
    open_issues = document.validation_issues.filter(is_resolved=False).count()
    log_event(document, ProcessingStage.VALIDATION,
              f"Validation finished: {open_issues} issue(s), status {final_status}",
              duration_ms=_ms(started))

    if invoices and embeddings_available():
        started = time.monotonic()
        try:
            embed_invoices(invoices)
            log_event(document, ProcessingStage.EMBEDDING, f"Embedded {len(invoices)} invoice(s)",
                      duration_ms=_ms(started))
        except Exception as exc:  # search degrades to keyword-only; never fail the document for it
            logger.warning("embedding failed for %s: %s", document_id, exc)
            log_event(document, ProcessingStage.EMBEDDING, "Embedding failed; semantic search unavailable "
                      "for this document.", EventLevel.WARNING, {"error": type(exc).__name__})

    document.refresh_from_db(fields=["started_at"])
    now = timezone.now()
    elapsed = int((now - document.started_at).total_seconds() * 1000) if document.started_at else None
    set_status(document_id, final_status, progress=100, processed_at=now, processing_ms=elapsed)
