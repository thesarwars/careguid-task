import logging

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..helpers.embeddings import embeddings_available
from ..helpers.filters import base_invoices
from ..helpers.keyword import keyword_invoices, keyword_pages
from ..helpers.semantic import reciprocal_rank_fusion, semantic_invoices
from ..serializers import SearchQuerySerializer, SearchResultSerializer

logger = logging.getLogger(__name__)


class SearchView(APIView):
    """Keyword (full-text), semantic (vector) or hybrid search across processed documents."""

    @extend_schema(parameters=[SearchQuerySerializer], responses=SearchResultSerializer)
    def get(self, request):
        params = SearchQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        text, mode, limit = data["q"], data["mode"], data["limit"]
        qs = base_invoices(request.user, data)

        notice = None
        semantic_ok = embeddings_available()
        if mode != "keyword" and not semantic_ok:
            notice = "Semantic search is not configured; showing keyword results."
            mode = "keyword"

        keyword_hits = keyword_invoices(qs, text, limit) if mode in ("keyword", "hybrid") else []
        semantic_hits = []
        if mode in ("semantic", "hybrid"):
            try:
                semantic_hits = semantic_invoices(qs, text, limit)
            except Exception as exc:  # embedding API down: degrade, don't 500
                logger.warning("semantic search failed: %s", exc)
                notice = "Semantic search is temporarily unavailable; showing keyword results."
                keyword_hits = keyword_hits or keyword_invoices(qs, text, limit)
                mode = "keyword"

        if mode == "hybrid":
            invoices = reciprocal_rank_fusion(keyword_hits, semantic_hits, limit=limit)
        else:
            invoices = semantic_hits if mode == "semantic" else keyword_hits

        pages = keyword_pages(request.user, text, min(limit, 20), data.get("document"))
        body = {"query": text, "mode": mode, "semantic_available": semantic_ok, "notice": notice,
                "invoices": invoices, "pages": pages}
        return Response(SearchResultSerializer(body).data)
