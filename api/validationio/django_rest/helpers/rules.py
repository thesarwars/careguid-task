"""Field-level rules: presence, numeric sanity, dates, currency, confidence."""

import datetime as dt

from django.utils import timezone

from extractionio.models import Invoice
from validationio.choices import IssueSeverity, RuleCode

from .types import Issue

REQUIRED = {
    "invoice_number": IssueSeverity.ERROR,
    "invoice_date": IssueSeverity.ERROR,
    "supplier_name": IssueSeverity.ERROR,
    "total": IssueSeverity.ERROR,
    "currency": IssueSeverity.WARNING,
    "customer_name": IssueSeverity.WARNING,
    "subtotal": IssueSeverity.INFO,
    "tax": IssueSeverity.INFO,
}
LOW_CONFIDENCE_THRESHOLD = 0.6
EARLIEST_DATE = dt.date(2000, 1, 1)
FUTURE_GRACE_DAYS = 30
LABELS = {
    "invoice_number": "Invoice number", "invoice_date": "Invoice date", "supplier_name": "Supplier name",
    "customer_name": "Customer name", "subtotal": "Subtotal", "tax": "Tax", "total": "Total",
    "currency": "Currency",
}


def check_required(invoice: Invoice) -> list[Issue]:
    issues = []
    for field, severity in REQUIRED.items():
        if getattr(invoice, field) in (None, ""):
            raw = (invoice.raw_output or {}).get(field)
            if raw not in (None, "") and field in ("subtotal", "tax", "total"):
                issues.append(Issue(RuleCode.INVALID_NUMBER, IssueSeverity.ERROR,
                                    f"{LABELS[field]} '{raw}' is not a valid number.", field, {"raw": raw}))
            elif raw not in (None, "") and field == "invoice_date":
                issues.append(Issue(RuleCode.INVALID_DATE, IssueSeverity.ERROR,
                                    f"Invoice date '{raw}' is not a valid date.", field, {"raw": raw}))
            elif raw not in (None, "") and field == "currency":
                issues.append(Issue(RuleCode.INVALID_CURRENCY, IssueSeverity.WARNING,
                                    f"Currency '{raw}' is not a recognised ISO 4217 code.", field, {"raw": raw}))
            else:
                issues.append(Issue(RuleCode.MISSING_FIELD, severity, f"{LABELS[field]} is missing.", field))
    return issues


def check_numbers(invoice: Invoice, items: list) -> list[Issue]:
    issues = []
    credit_note = invoice.total is not None and invoice.total < 0
    for field in ("subtotal", "tax", "total"):
        value = getattr(invoice, field)
        if value is not None and value < 0 and not credit_note:
            issues.append(Issue(RuleCode.NEGATIVE_AMOUNT, IssueSeverity.WARNING,
                                f"{LABELS[field]} is negative ({value}).", field))
    if invoice.total is not None and invoice.total > 0:
        if invoice.tax is not None and invoice.tax > invoice.total:
            issues.append(Issue(RuleCode.INVALID_NUMBER, IssueSeverity.ERROR,
                                f"Tax {invoice.tax} exceeds the total {invoice.total}.", "tax"))
        if invoice.subtotal is not None and invoice.tax is not None and invoice.tax >= 0 \
                and invoice.subtotal > invoice.total:
            issues.append(Issue(RuleCode.INVALID_NUMBER, IssueSeverity.ERROR,
                                f"Subtotal {invoice.subtotal} exceeds the total {invoice.total}.", "subtotal"))
    if invoice.total == 0:
        issues.append(Issue(RuleCode.INVALID_NUMBER, IssueSeverity.WARNING, "Total is zero.", "total"))
    for item in items:
        if item.quantity is not None and item.quantity < 0 and not credit_note:
            issues.append(Issue(RuleCode.NEGATIVE_AMOUNT, IssueSeverity.WARNING,
                                f"Line {item.position} has a negative quantity.", f"line_items[{item.position}]"))
    return issues


def check_date(invoice: Invoice) -> list[Issue]:
    date = invoice.invoice_date
    if date is None:
        return []
    latest = timezone.localdate() + dt.timedelta(days=FUTURE_GRACE_DAYS)
    if date < EARLIEST_DATE or date > latest:
        return [Issue(RuleCode.INVALID_DATE, IssueSeverity.WARNING,
                      f"Invoice date {date.isoformat()} is implausible.", "invoice_date")]
    return []


def check_confidence(invoice: Invoice) -> list[Issue]:
    issues = []
    conf = invoice.field_confidence or {}
    for field in LABELS:
        value = getattr(invoice, field)
        score = conf.get(field)
        if value not in (None, "") and score is not None and score < LOW_CONFIDENCE_THRESHOLD:
            issues.append(Issue(RuleCode.LOW_CONFIDENCE, IssueSeverity.WARNING,
                                f"{LABELS[field]} was extracted with low confidence ({score:.2f}).",
                                field, {"confidence": score}))
    return issues
