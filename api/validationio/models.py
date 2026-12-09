from django.conf import settings
from django.db import models

from documentsio.models import Document
from extractionio.models import Invoice

from .choices import CrossVerificationStatus, IssueSeverity, MatchOutcome, RuleCode


class ValidationIssue(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="validation_issues")
    invoice = models.ForeignKey(
        Invoice, null=True, blank=True, on_delete=models.CASCADE, related_name="validation_issues"
    )
    rule = models.CharField(max_length=32, choices=RuleCode.choices, db_index=True)
    severity = models.CharField(max_length=8, choices=IssueSeverity.choices)
    field = models.CharField(max_length=64, blank=True)
    message = models.CharField(max_length=500)
    details = models.JSONField(default=dict, blank=True)
    is_resolved = models.BooleanField(default=False, db_index=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["document", "is_resolved"])]

    def __str__(self) -> str:
        return f"[{self.severity}] {self.rule}: {self.message}"


class CrossVerification(models.Model):
    """Compare invoices of a source document against a target (PDF↔PDF or PDF↔Excel)."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    source_document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="+")
    target_document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="+")
    status = models.CharField(
        max_length=16, choices=CrossVerificationStatus.choices, default=CrossVerificationStatus.PENDING
    )
    tolerance = models.DecimalField(max_digits=10, decimal_places=4, default="0.01")
    summary = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Cross-verification #{self.pk} ({self.status})"


class CrossVerificationItem(models.Model):
    verification = models.ForeignKey(CrossVerification, on_delete=models.CASCADE, related_name="items")
    invoice_number = models.CharField(max_length=128, blank=True)
    source_invoice = models.ForeignKey(Invoice, null=True, on_delete=models.SET_NULL, related_name="+")
    target_invoice = models.ForeignKey(Invoice, null=True, on_delete=models.SET_NULL, related_name="+")
    outcome = models.CharField(max_length=16, choices=MatchOutcome.choices)
    differences = models.JSONField(default=list, blank=True, help_text="[{field, source, target}]")

    class Meta:
        ordering = ["verification", "invoice_number"]

    def __str__(self) -> str:
        return f"{self.invoice_number or '?'}: {self.outcome}"
