"""Gemini embeddings for semantic search (vectors stored in pgvector)."""

import logging
import math

from django.conf import settings

logger = logging.getLogger(__name__)

BATCH = 100
_client = None


class EmbeddingUnavailable(Exception):
    pass


def embeddings_available() -> bool:
    return bool(settings.GEMINI_API_KEY)


def _get_client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def _normalise(vector: list[float]) -> list[float]:
    # Truncated Gemini embeddings (< 3072 dims) are not unit length; cosine search wants them to be.
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    if not embeddings_available():
        raise EmbeddingUnavailable("GEMINI_API_KEY is not configured.")
    from google.genai import types

    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH):
        chunk = [t[:8000] or " " for t in texts[start : start + BATCH]]
        result = _get_client().models.embed_content(
            model=settings.GEMINI_EMBEDDING_MODEL,
            contents=chunk,
            config=types.EmbedContentConfig(
                task_type=task_type, output_dimensionality=settings.EMBEDDING_DIMENSIONS
            ),
        )
        vectors += [_normalise(list(e.values)) for e in result.embeddings]
    return vectors


def embed_query(text: str) -> list[float]:
    return embed_texts([text], task_type="RETRIEVAL_QUERY")[0]


def invoice_embedding_text(invoice) -> str:
    items = "; ".join(i.description for i in invoice.line_items.all()[:50] if i.description)
    parts = [
        f"Invoice {invoice.invoice_number or 'unknown number'}",
        f"from {invoice.supplier_name}" if invoice.supplier_name else "",
        f"to {invoice.customer_name}" if invoice.customer_name else "",
        f"dated {invoice.invoice_date.isoformat()}" if invoice.invoice_date else "",
        f"total {invoice.total} {invoice.currency or ''}".strip() if invoice.total is not None else "",
        f"Items: {items}" if items else "",
        invoice.extraction_notes or "",
        f"Document: {invoice.document.original_name}",
    ]
    return ". ".join(p for p in parts if p)


def embed_invoices(invoices) -> int:
    invoices = list(invoices)
    if not invoices:
        return 0
    vectors = embed_texts([invoice_embedding_text(i) for i in invoices])
    from extractionio.models import Invoice

    for invoice, vector in zip(invoices, vectors, strict=True):
        invoice.embedding = vector
    Invoice.objects.bulk_update(invoices, ["embedding"])
    return len(invoices)
