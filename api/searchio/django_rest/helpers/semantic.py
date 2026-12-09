"""Vector similarity search over invoice embeddings (pgvector cosine distance)."""

from pgvector.django import CosineDistance

from .embeddings import embed_query

# Gemini similarities for unrelated business text sit around 0.45-0.55, so a fixed floor alone is
# not selective: keep hits above the floor AND close to the best match.
MIN_SIMILARITY = 0.45
RELATIVE_WINDOW = 0.08


def semantic_invoices(qs, text: str, limit: int):
    vector = embed_query(text)
    results = (
        qs.filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[:limit]
    )
    scored = []
    for inv in results:
        inv.score = round(1 - float(inv.distance), 4)
        scored.append(inv)
    if not scored:
        return []
    cutoff = max(MIN_SIMILARITY, scored[0].score - RELATIVE_WINDOW)
    return [inv for inv in scored if inv.score >= cutoff]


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
