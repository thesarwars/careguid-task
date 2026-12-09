from django.db import transaction

from documentsio.models import Document


def enqueue_processing(document: Document) -> None:
    """Queue the document after the surrounding transaction commits (never before the row exists)."""

    def _send():
        from documentsio.tasks import process_document

        result = process_document.delay(str(document.pk))
        Document.objects.filter(pk=document.pk).update(task_id=result.id or "")

    transaction.on_commit(_send)
