"""Run every rule for a document, store issues and decide whether it needs manual review."""

from django.db import transaction
from django.db.models import Avg

from documentsio.choices import DocumentStatus, PageSource
from documentsio.models import Document
from extractionio.choices import ReviewStatus
from extractionio.models import Invoice
from validationio.choices import REVIEW_SEVERITIES, IssueSeverity, RuleCode
from validationio.models import ValidationIssue

from .duplicates import check_duplicates
from .rules import check_confidence, check_date, check_numbers, check_required
from .totals import check_totals
from .types import Issue

LOW_OCR_THRESHOLD = 60.0


def validate_invoice(invoice: Invoice) -> list[Issue]:
    items = list(invoice.line_items.all())
    return (
        check_required(invoice)
        + check_numbers(invoice, items)
        + check_date(invoice)
        + check_totals(invoice, items)
        + check_duplicates(invoice)
        + check_confidence(invoice)
    )


def validate_document_level(document: Document) -> list[Issue]:
    issues: list[Issue] = []
    if document.duplicate_of_id:
        original = document.duplicate_of
        issues.append(Issue(RuleCode.DUPLICATE_FILE, IssueSeverity.WARNING,
                            f"This exact file was already uploaded as '{original.original_name}'.",
                            details={"document_id": str(original.pk)}))
    ocr = document.pages.filter(source=PageSource.OCR, ocr_confidence__isnull=False)
    mean = ocr.aggregate(avg=Avg("ocr_confidence"))["avg"]
    if mean is not None and mean < LOW_OCR_THRESHOLD:
        issues.append(Issue(RuleCode.LOW_OCR_QUALITY, IssueSeverity.WARNING,
                            f"Scan quality is poor (mean OCR confidence {mean:.0f}%). Check values against the image.",
                            details={"mean_confidence": round(mean, 1),
                                     "low_pages": list(ocr.filter(ocr_confidence__lt=LOW_OCR_THRESHOLD)
                                                       .values_list("page_number", flat=True)[:50])}))
    if not document.invoices.exists():
        issues.append(Issue(RuleCode.NO_INVOICE_FOUND, IssueSeverity.ERROR,
                            "No invoice data could be found in this document."))
    return issues


def _store(document: Document, invoice: Invoice | None, issues: list[Issue]) -> None:
    ValidationIssue.objects.bulk_create(
        ValidationIssue(document=document, invoice=invoice, rule=i.rule, severity=i.severity,
                        field=i.field, message=i.message[:500], details=i.details)
        for i in issues
    )


@transaction.atomic
def validate_document(document: Document) -> DocumentStatus:
    """Recompute all issues for the document; returns the resulting document status."""
    document.validation_issues.filter(is_resolved=False).delete()
    needs_review = False
    for invoice in document.invoices.all():
        issues = validate_invoice(invoice)
        _store(document, invoice, issues)
        flagged = any(i.severity in REVIEW_SEVERITIES for i in issues)
        if invoice.review_status not in (ReviewStatus.APPROVED, ReviewStatus.REJECTED):
            invoice.review_status = ReviewStatus.NEEDS_REVIEW if flagged else ReviewStatus.AUTO_APPROVED
            invoice.save(update_fields=["review_status", "updated_at"])
        needs_review |= invoice.review_status == ReviewStatus.NEEDS_REVIEW
    doc_issues = validate_document_level(document)
    _store(document, None, doc_issues)
    needs_review |= any(i.severity in REVIEW_SEVERITIES for i in doc_issues)
    return DocumentStatus.NEEDS_REVIEW if needs_review else DocumentStatus.COMPLETED


def refresh_document_status(document: Document) -> DocumentStatus:
    """Status after a reviewer acted (approve/reject/resolve) without re-running the rules."""
    pending = document.invoices.filter(review_status=ReviewStatus.NEEDS_REVIEW).exists()
    doc_level = document.validation_issues.filter(
        invoice__isnull=True, is_resolved=False, severity__in=list(REVIEW_SEVERITIES)
    ).exists()
    status = DocumentStatus.NEEDS_REVIEW if pending or doc_level else DocumentStatus.COMPLETED
    Document.objects.filter(pk=document.pk).update(status=status)
    return status
