import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models

from .choices import DocumentStatus, EventLevel, FileType, PageSource, ProcessingStage


def document_upload_path(instance: "Document", filename: str) -> str:
    # Never trust the client filename on disk: store under a UUID, keep the extension only.
    from .django_rest.helpers.paths import storage_path_for

    return storage_path_for(instance, filename)


class Document(models.Model):
    """One uploaded file. A single file may contain many invoices (see extractionio.Invoice)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    batch_id = models.UUIDField(db_index=True, help_text="Groups files uploaded in one request.")

    original_name = models.CharField(max_length=255)
    file = models.FileField(upload_to=document_upload_path, max_length=500)
    file_type = models.CharField(max_length=16, choices=FileType.choices)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    duplicate_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="duplicates"
    )

    status = models.CharField(
        max_length=16, choices=DocumentStatus.choices, default=DocumentStatus.QUEUED, db_index=True
    )
    progress = models.PositiveSmallIntegerField(default=0, help_text="0-100")
    page_count = models.PositiveIntegerField(default=0)
    parsed_pages = models.PositiveIntegerField(default=0)
    ocr_page_count = models.PositiveIntegerField(default=0)
    sheet_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    task_id = models.CharField(max_length=255, blank=True)

    started_at = models.DateTimeField(null=True, blank=True)
    processing_ms = models.PositiveIntegerField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "status"]), models.Index(fields=["owner", "sha256"])]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.status})"


class DocumentPage(models.Model):
    """Extracted text for one PDF page, image frame or spreadsheet sheet."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="pages")
    page_number = models.PositiveIntegerField()
    sheet_name = models.CharField(max_length=255, blank=True)
    source = models.CharField(max_length=16, choices=PageSource.choices)
    text = models.TextField(blank=True)
    table = models.JSONField(
        null=True, blank=True, help_text="Spreadsheet rows as {'columns': [...], 'rows': [[...]]}."
    )
    ocr_confidence = models.FloatField(null=True, blank=True, help_text="Mean Tesseract confidence 0-100.")
    search_vector = SearchVectorField(null=True, editable=False)

    class Meta:
        ordering = ["document", "page_number"]
        constraints = [
            models.UniqueConstraint(fields=["document", "page_number"], name="uniq_document_page")
        ]
        indexes = [GinIndex(fields=["search_vector"], name="page_search_gin")]

    def __str__(self) -> str:
        return f"{self.document_id} p{self.page_number}"


class ProcessingEvent(models.Model):
    """Append-only processing history / audit trail for a document."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="events")
    stage = models.CharField(max_length=16, choices=ProcessingStage.choices)
    level = models.CharField(max_length=8, choices=EventLevel.choices, default=EventLevel.INFO)
    message = models.CharField(max_length=500)
    details = models.JSONField(default=dict, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"[{self.level}] {self.stage}: {self.message}"
