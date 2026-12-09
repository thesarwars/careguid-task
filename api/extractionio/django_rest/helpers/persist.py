"""Persist extracted invoices with typed, normalised values (raw output kept for audit)."""

from django.contrib.postgres.search import SearchVector
from django.db import transaction

from documentsio.models import Document
from extractionio.models import Invoice, LineItem

from .extract import ExtractionRun
from .normalize import clean_text, normalize_currency, parse_amount, parse_date
from .prompts import PROMPT_VERSION
from .schema import HEADER_FIELDS

INVOICE_SEARCH_VECTOR = (
    SearchVector("invoice_number", weight="A", config="simple")
    + SearchVector("supplier_name", weight="A", config="english")
    + SearchVector("customer_name", weight="B", config="english")
    + SearchVector("extraction_notes", weight="D", config="english")
)


def overall_confidence(field_confidence: dict) -> float:
    values = [float(field_confidence.get(f, 0.0)) for f in HEADER_FIELDS]
    return round(sum(values) / len(values), 4) if values else 0.0


@transaction.atomic
def save_invoices(document: Document, run: ExtractionRun) -> list[Invoice]:
    document.invoices.all().delete()
    saved: list[Invoice] = []
    for sequence, record in enumerate(run.records, start=1):
        data = record.invoice
        date, ambiguous = parse_date(data.invoice_date)
        confidence = data.confidence.model_dump()
        if data.invoice_date and date is None:
            confidence["invoice_date"] = 0.0  # model returned something that is not a date
        notes = data.notes or ""
        if ambiguous and "ambiguous" not in notes.lower():
            notes = f"{notes} Date day/month order is ambiguous.".strip()
            confidence["invoice_date"] = min(confidence["invoice_date"], 0.5)
        currency = normalize_currency(data.currency)
        if data.currency and currency is None:
            notes = f"{notes} Unrecognised currency '{data.currency}'.".strip()
        invoice = Invoice.objects.create(
            document=document,
            sequence=sequence,
            page_start=data.page_start,
            page_end=data.page_end,
            invoice_number=clean_text(data.invoice_number, 128),
            invoice_date=date,
            supplier_name=clean_text(data.supplier_name),
            customer_name=clean_text(data.customer_name),
            subtotal=parse_amount(data.subtotal),
            tax=parse_amount(data.tax),
            total=parse_amount(data.total),
            currency=currency,
            field_confidence=confidence,
            overall_confidence=overall_confidence(confidence),
            raw_output=data.model_dump(),
            extraction_notes=notes,
            method=record.method,
            model_name=record.model_name,
            prompt_version=PROMPT_VERSION if record.method == "llm" else "",
        )
        LineItem.objects.bulk_create(
            LineItem(
                invoice=invoice,
                position=pos,
                description=clean_text(item.description, 2000),
                quantity=parse_amount(item.quantity),
                unit_price=parse_amount(item.unit_price),
                amount=parse_amount(item.amount),
            )
            for pos, item in enumerate(data.line_items, start=1)
        )
        saved.append(invoice)
    Invoice.objects.filter(document=document).update(search_vector=INVOICE_SEARCH_VECTOR)
    return saved
