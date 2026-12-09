"""Cross-verify two documents (PDF<->PDF, PDF<->Excel/CSV): match invoices by number, diff fields."""

import re
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from extractionio.models import Invoice
from validationio.choices import CrossVerificationStatus, MatchOutcome
from validationio.models import CrossVerification, CrossVerificationItem

TEXT_FIELDS = ("supplier_name", "customer_name", "currency")
AMOUNT_FIELDS = ("subtotal", "tax", "total")
COMPANY_SUFFIXES = re.compile(r"\b(ltd|limited|inc|incorporated|llc|plc|gmbh|co|corp|corporation|company|pvt|pte|sa|ag|bv)\b")


def normalise_name(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"[^a-z0-9 ]+", " ", value.lower())
    text = COMPANY_SUFFIXES.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalise_number(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def _fmt(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value.normalize())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def compare_invoices(source: Invoice, target: Invoice, tolerance: Decimal) -> list[dict]:
    diffs = []

    def add(field, a, b):
        diffs.append({"field": field, "source": _fmt(a), "target": _fmt(b)})

    for field in AMOUNT_FIELDS:
        a, b = getattr(source, field), getattr(target, field)
        if a is None and b is None:
            continue
        if a is None or b is None or abs(a - b) > tolerance:
            add(field, a, b)
    if source.invoice_date != target.invoice_date and (source.invoice_date or target.invoice_date):
        add("invoice_date", source.invoice_date, target.invoice_date)
    for field in TEXT_FIELDS:
        a, b = getattr(source, field), getattr(target, field)
        if not a and not b:
            continue
        same = (a or "").upper() == (b or "").upper() if field == "currency" else normalise_name(a) == normalise_name(b)
        if not same:
            add(field, a, b)
    src_items, tgt_items = list(source.line_items.all()), list(target.line_items.all())
    if src_items and tgt_items:
        if len(src_items) != len(tgt_items):
            add("line_item_count", len(src_items), len(tgt_items))
        src_sum = sum((i.amount or 0 for i in src_items), Decimal(0))
        tgt_sum = sum((i.amount or 0 for i in tgt_items), Decimal(0))
        if abs(src_sum - tgt_sum) > tolerance:
            add("line_item_sum", src_sum, tgt_sum)
    return diffs


def _index(invoices) -> tuple[dict[str, Invoice], list[Invoice]]:
    by_number: dict[str, Invoice] = {}
    unnumbered: list[Invoice] = []
    for inv in invoices:
        key = normalise_number(inv.invoice_number)
        if key and key not in by_number:
            by_number[key] = inv
        else:
            unnumbered.append(inv)
    return by_number, unnumbered


@transaction.atomic
def run_cross_verification(verification: CrossVerification) -> CrossVerification:
    verification.items.all().delete()
    tolerance = verification.tolerance
    source = Invoice.objects.filter(document=verification.source_document).prefetch_related("line_items")
    target = Invoice.objects.filter(document=verification.target_document).prefetch_related("line_items")
    src_index, src_loose = _index(source)
    tgt_index, tgt_loose = _index(target)

    items = []
    for key, src in src_index.items():
        tgt = tgt_index.get(key)
        if tgt is None:
            items.append(CrossVerificationItem(verification=verification, invoice_number=src.invoice_number,
                                               source_invoice=src, outcome=MatchOutcome.ONLY_IN_SOURCE))
            continue
        diffs = compare_invoices(src, tgt, tolerance)
        items.append(CrossVerificationItem(
            verification=verification, invoice_number=src.invoice_number, source_invoice=src,
            target_invoice=tgt, outcome=MatchOutcome.MISMATCHED if diffs else MatchOutcome.MATCHED,
            differences=diffs,
        ))
    for key, tgt in tgt_index.items():
        if key not in src_index:
            items.append(CrossVerificationItem(verification=verification, invoice_number=tgt.invoice_number,
                                               target_invoice=tgt, outcome=MatchOutcome.ONLY_IN_TARGET))
    for inv in src_loose:
        items.append(CrossVerificationItem(verification=verification, invoice_number=inv.invoice_number or "",
                                           source_invoice=inv, outcome=MatchOutcome.ONLY_IN_SOURCE))
    for inv in tgt_loose:
        items.append(CrossVerificationItem(verification=verification, invoice_number=inv.invoice_number or "",
                                           target_invoice=inv, outcome=MatchOutcome.ONLY_IN_TARGET))
    CrossVerificationItem.objects.bulk_create(items)

    counts = {o.value: 0 for o in MatchOutcome}
    for item in items:
        counts[item.outcome] += 1
    verification.summary = {**counts, "source_invoices": source.count(), "target_invoices": target.count()}
    all_matched = items and counts[MatchOutcome.MATCHED] == len(items)
    verification.status = CrossVerificationStatus.MATCHED if all_matched else CrossVerificationStatus.MISMATCHED
    verification.completed_at = timezone.now()
    verification.save()
    return verification
