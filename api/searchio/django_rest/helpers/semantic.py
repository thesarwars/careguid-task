"""Vector similarity search over invoice embeddings (pgvector cosine distance)."""

from pgvector.django import CosineDistance

from .embeddings import embed_query

MIN_SIMILARITY = 0.35


def semantic_invoices(qs, text: str, limit: int):
    vector = embed_query(text)
    results = (
        qs.filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[:limit]
    )
    hits = []
    for inv in results:
        inv.score = round(1 - float(inv.distance), 4)
        if inv.score >= MIN_SIMILARITY:
            hits.append(inv)
    return hits


def reciprocal_rank_fusion(*ranked_lists, k: int = 60, limit: int = 20):
    """Merge ranked lists without needing comparable scores."""
    scores: dict[int, float] = {}
    objects: dict[int, object] = {}
    for ranked in ranked_lists:
        for position, obj in enumerate(ranked, start=1):
            scores[obj.pk] = scores.get(obj.pk, 0.0) + 1.0 / (k + position)
            objects.setdefault(obj.pk, obj)
    merged = sorted(objects.values(), key=lambda o: scores[o.pk], reverse=True)[:limit]
    for obj in merged:
        obj.score = round(scores[obj.pk], 5)
    return merged
