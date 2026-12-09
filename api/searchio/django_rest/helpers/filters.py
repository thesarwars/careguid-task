from django.db.models import QuerySet

from extractionio.models import Invoice

FILTER_LOOKUPS = {
    "supplier": "supplier_name__icontains",
    "customer": "customer_name__icontains",
    "currency": "currency__iexact",
    "review_status": "review_status",
    "date_from": "invoice_date__gte",
    "date_to": "invoice_date__lte",
    "total_min": "total__gte",
    "total_max": "total__lte",
    "file_type": "document__file_type",
    "document": "document_id",
}


def base_invoices(user, filters: dict) -> QuerySet:
    qs = Invoice.objects.filter(document__owner=user).select_related("document")
    applied = {FILTER_LOOKUPS[k]: v for k, v in filters.items() if k in FILTER_LOOKUPS and v not in (None, "")}
    return qs.filter(**applied)
