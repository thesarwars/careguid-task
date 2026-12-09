"""Apply reviewer corrections: typed parsing, audit trail, confidence reset and re-validation."""

import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from documentsio.choices import ProcessingStage
from documentsio.django_rest.helpers.events import log_event
from documentsio.django_rest.helpers.pipeline import set_status
from extractionio.choices import ReviewStatus
from extractionio.models import Correction, Invoice, LineItem
from validationio.django_rest.helpers.runner import refresh_document_status, validate_document

from .normalize import clean_text, normalize_currency, parse_amount, parse_date
from .persist import INVOICE_SEARCH_VECTOR, overall_confidence

logger = logging.getLogger(__name__)


class CorrectionError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__("Invalid correction")
        self.errors = errors


def _json(value):
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def parse_field(field: str, value):
    """Return the typed value or raise ValueError with a reviewer-friendly message."""
    if value in (None, ""):
        return None
    if field in ("subtotal", "tax", "total"):
        parsed = parse_amount(value)
        if parsed is None:
            raise ValueError("must be a number")
        return parsed
    if field == "invoice_date":
        parsed, _ = parse_date(value)
        if parsed is None:
            raise ValueError("must be a date (YYYY-MM-DD)")
        return parsed
    if field == "currency":
        parsed = normalize_currency(value)
        if parsed is None:
            raise ValueError("must be an ISO 4217 code such as USD")
        return parsed
    limit = 128 if field == "invoice_number" else 255
    return clean_text(value, limit)


def _line_items_snapshot(invoice: Invoice) -> list[dict]:
    return [
        {"description": li.description, "quantity": _json(li.quantity),
         "unit_price": _json(li.unit_price), "amount": _json(li.amount)}
        for li in invoice.line_items.all()
    ]


def _parse_line_items(items: list[dict]) -> list[LineItem]:
    parsed, errors = [], {}
    for pos, item in enumerate(items, start=1):
        row = LineItem(position=pos, description=clean_text(item.get("description"), 2000))
        for key in ("quantity", "unit_price", "amount"):
            raw = item.get(key)
            value = parse_amount(raw) if raw not in (None, "") else None
            if raw not in (None, "") and value is None:
                errors[f"line_items[{pos}].{key}"] = "must be a number"
            setattr(row, key, value)
        parsed.append(row)
    if errors:
        raise CorrectionError(errors)
    return parsed


@transaction.atomic
def apply_corrections(invoice: Invoice, fields: dict, line_items: list | None, user, reason: str = "") -> Invoice:
    errors: dict[str, str] = {}
    typed: dict = {}
    for field, value in fields.items():
        try:
            typed[field] = parse_field(field, value)
        except ValueError as exc:
            errors[field] = str(exc)
    new_items = None
    if line_items is not None:
        try:
            new_items = _parse_line_items(line_items)
        except CorrectionError as exc:
            errors.update(exc.errors)
    if errors:
        raise CorrectionError(errors)

    confidence = dict(invoice.field_confidence or {})
    changed = []
    for field, value in typed.items():
        old = getattr(invoice, field)
        if old == value:
            continue
        Correction.objects.create(invoice=invoice, field=field, old_value=_json(old), new_value=_json(value),
                                  reason=reason[:500], corrected_by=user)
        setattr(invoice, field, value)
        confidence[field] = 1.0  # human-verified
        changed.append(field)

    if new_items is not None:
        old_snapshot = _line_items_snapshot(invoice)
        invoice.line_items.all().delete()
        for item in new_items:
            item.invoice = invoice
        LineItem.objects.bulk_create(new_items)
        new_snapshot = _line_items_snapshot(invoice)
        if new_snapshot != old_snapshot:
            Correction.objects.create(invoice=invoice, field="line_items", old_value=old_snapshot,
                                      new_value=new_snapshot, reason=reason[:500], corrected_by=user)
            confidence["line_items"] = 1.0
            changed.append("line_items")

    if not changed:
        return invoice

    invoice.field_confidence = confidence
    invoice.overall_confidence = overall_confidence(confidence)
    invoice.is_corrected = True
    invoice.review_status = ReviewStatus.PENDING  # re-decided by validation below
    invoice.save()
    Invoice.objects.filter(pk=invoice.pk).update(search_vector=INVOICE_SEARCH_VECTOR)

    document = invoice.document
    status = validate_document(document)
    set_status(document.pk, status)
    log_event(document, ProcessingStage.CORRECTION,
              f"{user.get_username()} corrected {', '.join(changed)} on invoice {invoice.invoice_number or invoice.pk}",
              details={"invoice_id": invoice.pk, "fields": changed, "reason": reason})
    transaction.on_commit(lambda: _reembed(invoice.pk))
    invoice.refresh_from_db()
    return invoice


def _reembed(invoice_id: int) -> None:
    from searchio.django_rest.helpers.embeddings import embed_invoices, embeddings_available

    if not embeddings_available():
        return
    try:
        embed_invoices(Invoice.objects.filter(pk=invoice_id).select_related("document"))
    except Exception as exc:  # keyword search still works; never fail a correction on this
        logger.warning("re-embedding invoice %s failed: %s", invoice_id, exc)


@transaction.atomic
def set_review_decision(invoice: Invoice, approved: bool, user, note: str = "") -> Invoice:
    invoice.review_status = ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED
    invoice.save(update_fields=["review_status", "updated_at"])
    if approved:
        invoice.validation_issues.filter(is_resolved=False).update(
            is_resolved=True, resolved_by=user, resolved_at=timezone.now()
        )
    refresh_document_status(invoice.document)
    log_event(invoice.document, ProcessingStage.CORRECTION,
              f"{user.get_username()} {'approved' if approved else 'rejected'} invoice "
              f"{invoice.invoice_number or invoice.pk}", details={"invoice_id": invoice.pk, "note": note})
    return invoice
