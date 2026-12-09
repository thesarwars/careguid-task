"""Postgres full-text search over invoices (weighted fields) and raw page text (with snippets)."""

from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank
from django.db.models import F, Q, Value
from django.db.models.functions import Greatest

from documentsio.models import DocumentPage


def _query(text: str) -> SearchQuery:
    return SearchQuery(text, search_type="websearch", config="english") | SearchQuery(
        text, search_type="websearch", config="simple"
    )


def keyword_invoices(qs, text: str, limit: int):
    query = _query(text)
    # Exact-ish identifier matches (invoice numbers tokenise poorly) get a fixed high rank.
    return list(
        qs.annotate(rank=SearchRank(F("search_vector"), query))
        .filter(Q(search_vector=query) | Q(invoice_number__icontains=text) | Q(supplier_name__icontains=text))
        .annotate(score=Greatest(F("rank"), Value(0.0)))
        .order_by("-score", "-created_at")[:limit]
    )


def keyword_pages(user, text: str, limit: int, document_id=None):
    query = _query(text)
    qs = DocumentPage.objects.filter(document__owner=user, search_vector=query)
    if document_id:
        qs = qs.filter(document_id=document_id)
    return list(
        qs.annotate(
            rank=SearchRank(F("search_vector"), query),
            snippet=SearchHeadline("text", query, config="english", start_sel="<mark>", stop_sel="</mark>",
                                   max_words=35, min_words=15, max_fragments=2),
        )
        .select_related("document")
        .order_by("-rank")[:limit]
    )
