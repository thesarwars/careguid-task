from documentsio.choices import EventLevel, ProcessingStage
from documentsio.models import Document, ProcessingEvent


def log_event(
    document: Document | str,
    stage: ProcessingStage,
    message: str,
    level: EventLevel = EventLevel.INFO,
    details: dict | None = None,
    duration_ms: int | None = None,
) -> ProcessingEvent:
    document_id = document.pk if isinstance(document, Document) else document
    return ProcessingEvent.objects.create(
        document_id=document_id,
        stage=stage,
        level=level,
        message=message[:500],
        details=details or {},
        duration_ms=duration_ms,
    )
