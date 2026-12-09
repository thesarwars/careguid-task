"""Duplicate invoice detection across everything the same user has uploaded."""

from django.db.models import Q
from django.db.models.functions import Lower, Trim

from extractionio.models import Invoice
from validationio.choices import IssueSeverity, RuleCode

from .types import Issue


def find_duplicates(invoice: Invoice) -> list[Invoice]:
    if not invoice.invoice_number:
        return []
    qs = (
        Invoice.objects.filter(document__owner_id=invoice.document.owner_id)
        .exclude(pk=invoice.pk)
        .exclude(document_id__in=_same_file_ids(invoice))  # same file re-upload is reported separately
        .annotate(num=Lower(Trim("invoice_number")), sup=Lower(Trim("supplier_name")))
        .filter(num=invoice.invoice_number.strip().lower())
        .select_related("document")
    )
    if invoice.supplier_name:
        qs = qs.filter(Q(sup=invoice.supplier_name.strip().lower()) | Q(supplier_name__isnull=True))
    elif invoice.total is not None:
        qs = qs.filter(total=invoice.total)
    return list(qs[:10])


def _same_file_ids(invoice: Invoice) -> list:
    doc = invoice.document
    ids = [doc.duplicate_of_id] if doc.duplicate_of_id else []
    ids += list(doc.duplicates.values_list("pk", flat=True))
    return ids


def check_duplicates(invoice: Invoice) -> list[Issue]:
    matches = find_duplicates(invoice)
    if not matches:
        return []
    names = ", ".join(sorted({m.document.original_name for m in matches}))
    return [Issue(
        RuleCode.DUPLICATE_INVOICE, IssueSeverity.WARNING,
        f"Invoice {invoice.invoice_number} also appears in: {names}.",
        "invoice_number",
        {"matches": [{"invoice_id": m.pk, "document_id": str(m.document_id),
                      "document_name": m.document.original_name, "total": str(m.total)} for m in matches]},
    )]
