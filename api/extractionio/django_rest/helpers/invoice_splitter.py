"""Split long documents into LLM-sized page windows and merge invoices that straddle windows."""

import re

from .schema import HEADER_FIELDS, ExtractedInvoice

INVOICE_START = re.compile(
    r"\b(tax\s+)?invoice\b\s*(no\.?|number|#|num\.?)?\s*[:#]?\s*[A-Z0-9][\w\-/]{2,}", re.IGNORECASE
)


def looks_like_invoice_start(text: str) -> bool:
    return bool(INVOICE_START.search(text[:1500]))


def build_windows(
    pages: list[tuple[int, str]], max_chars: int, max_pages: int
) -> list[list[tuple[int, str]]]:
    """Greedy windows bounded by characters and pages; prefer to cut where a new invoice begins."""
    windows: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    size = 0
    for number, text in pages:
        if not text.strip():
            continue
        page_len = len(text)
        full = current and (size + page_len > max_chars or len(current) >= max_pages)
        # Cut early at an invoice boundary once the window is reasonably full.
        early = current and looks_like_invoice_start(text) and size > max_chars * 0.6
        if full or early:
            windows.append(current)
            current, size = [], 0
        if page_len > max_chars:  # one gigantic page: split it, keep the page number
            for i in range(0, page_len, max_chars):
                windows.append([(number, text[i : i + max_chars])])
            continue
        current.append((number, text))
        size += page_len
    if current:
        windows.append(current)
    return windows


def _key(inv: ExtractedInvoice) -> tuple[str, str] | None:
    if not inv.invoice_number:
        return None
    supplier = (inv.supplier_name or "").strip().lower()
    return inv.invoice_number.strip().lower(), supplier


def _merge(a: ExtractedInvoice, b: ExtractedInvoice) -> ExtractedInvoice:
    merged = a.model_copy(deep=True)
    for field in HEADER_FIELDS:
        av, bv = getattr(a, field), getattr(b, field)
        ac, bc = getattr(a.confidence, field), getattr(b.confidence, field)
        if av is None or (bv is not None and bc > ac):
            setattr(merged, field, bv)
            setattr(merged.confidence, field, bc)
    merged.line_items = a.line_items + b.line_items
    merged.confidence.line_items = min(a.confidence.line_items or 1, b.confidence.line_items or 1)
    pages = [p for p in (a.page_start, a.page_end, b.page_start, b.page_end) if p is not None]
    merged.page_start, merged.page_end = (min(pages), max(pages)) if pages else (None, None)
    merged.notes = "; ".join(n for n in (a.notes, b.notes) if n) or None
    return merged


def merge_split_invoices(invoices: list[ExtractedInvoice]) -> list[ExtractedInvoice]:
    """Combine fragments of one invoice that were extracted from adjacent windows."""
    result: list[ExtractedInvoice] = []
    for inv in invoices:
        prev = result[-1] if result else None
        adjacent = (
            prev is not None
            and prev.page_end is not None
            and inv.page_start is not None
            and inv.page_start - prev.page_end <= 1
        )
        key_prev, key_inv = (_key(prev) if prev else None), _key(inv)
        same_number = key_prev is not None and key_inv is not None and key_prev[0] == key_inv[0]
        # A headerless fragment right after an invoice that was flagged as continuing.
        continuation = (
            key_inv is None
            and prev is not None
            and "continu" in f"{prev.notes or ''} {inv.notes or ''}".lower()
        )
        if adjacent and (same_number or continuation):
            result[-1] = _merge(prev, inv)
        else:
            result.append(inv)
    return result
