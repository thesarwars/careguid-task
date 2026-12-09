from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from pgvector.django import HnswIndex, VectorField

from documentsio.models import Document

from .choices import ExtractionMethod, ReviewStatus

MONEY = {"max_digits": 18, "decimal_places": 4, "null": True, "blank": True}


class Invoice(models.Model):
    """Structured invoice data extracted from a document (or a page range of one)."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="invoices")
    sequence = models.PositiveIntegerField(default=1, help_text="Order of this invoice within the document.")
    page_start = models.PositiveIntegerField(null=True, blank=True)
    page_end = models.PositiveIntegerField(null=True, blank=True)

    # Extracted fields: NULL means "not found / not certain" — values are never invented.
    invoice_number = models.CharField(max_length=128, blank=True, null=True, db_index=True)
    invoice_date = models.DateField(null=True, blank=True)
    supplier_name = models.CharField(max_length=255, blank=True, null=True, db_index=True)
    customer_name = models.CharField(max_length=255, blank=True, null=True)
    subtotal = models.DecimalField(**MONEY)
    tax = models.DecimalField(**MONEY)
    total = models.DecimalField(**MONEY)
    currency = models.CharField(max_length=3, blank=True, null=True, help_text="ISO 4217")

    field_confidence = models.JSONField(default=dict, blank=True)
    overall_confidence = models.FloatField(null=True, blank=True)
    raw_output = models.JSONField(default=dict, blank=True, help_text="Untouched model output for audit.")
    extraction_notes = models.TextField(blank=True)

    method = models.CharField(max_length=16, choices=ExtractionMethod.choices, default=ExtractionMethod.LLM)
    model_name = models.CharField(max_length=100, blank=True)
    prompt_version = models.CharField(max_length=20, blank=True)
    review_status = models.CharField(
        max_length=16, choices=ReviewStatus.choices, default=ReviewStatus.PENDING, db_index=True
    )
    is_corrected = models.BooleanField(default=False)

    embedding = VectorField(dimensions=settings.EMBEDDING_DIMENSIONS, null=True, blank=True)
    search_vector = SearchVectorField(null=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["document", "sequence"]
        indexes = [
            GinIndex(fields=["search_vector"], name="invoice_search_gin"),
            HnswIndex(
                name="invoice_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
            models.Index(fields=["supplier_name", "invoice_number"]),
            models.Index(fields=["invoice_date"]),
            models.Index(fields=["total"]),
        ]

    def __str__(self) -> str:
        return f"{self.invoice_number or '(no number)'} — {self.supplier_name or '(unknown supplier)'}"


class LineItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="line_items")
    position = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True, null=True)
    quantity = models.DecimalField(**MONEY)
    unit_price = models.DecimalField(**MONEY)
    amount = models.DecimalField(**MONEY)

    class Meta:
        ordering = ["invoice", "position"]

    def __str__(self) -> str:
        return f"{self.description or ''} {self.amount or ''}".strip()


class Correction(models.Model):
    """Audit trail of manual corrections made by reviewers."""

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="corrections")
    field = models.CharField(max_length=64)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    reason = models.CharField(max_length=500, blank=True)
    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="corrections"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.field}: {self.old_value!r} -> {self.new_value!r}"
