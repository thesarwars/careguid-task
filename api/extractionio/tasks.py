from celery import shared_task
from django.utils import timezone

from documentsio.choices import DocumentStatus
from documentsio.models import Document


@shared_task(name="extractionio.tasks.extract_document")
def extract_document(document_id: str) -> None:
    """Placeholder until the LLM extraction stage lands: mark parsing results as complete."""
    Document.objects.filter(pk=document_id).update(
        status=DocumentStatus.COMPLETED, progress=100, processed_at=timezone.now()
    )
