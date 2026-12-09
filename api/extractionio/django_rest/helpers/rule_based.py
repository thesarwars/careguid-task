"""Regex fallback used when no LLM is configured (local dev, CI, outages).

It only reports values that match an explicit label, so it under-extracts rather than guesses.
Confidence is capped well below LLM/mapped values so these records are routed to review.
"""

import re

from .normalize import normalize_currency, parse_amount, parse_date
from .schema import ExtractedInvoice, ExtractedLineItem, ExtractionResponse, FieldConfidence

RULE_CONFIDENCE = 0.5  # below the 0.6 review threshold on purpose
AMOUNT = r"([-(]?[$€£¥₹৳]?\s?[\d.,]+\)?)"

PATTERNS = {
    # label optional ("Invoice No: X" or "INVOICE INV-0001"); the value must contain a digit
    "invoice_number": re.compile(r"invoice\s*(?:no\.?|number|num\.?|#|id)?\s*[:#]?\s*([A-Z]*[\-/]?\d[\w\-/]{0,40})", re.I),
    "invoice_date": re.compile(r"(?:(?:invoice\s+)?date(?:\s+of\s+issue)?|issued(?:\s+on)?)\s*[:\-]?\s*([0-9A-Za-z][0-9A-Za-z ,./\-]{5,20}\d)", re.I),
    "customer_name": re.compile(r"(?:bill(?:ed)?\s+to|sold\s+to|customer|^\s*to)\s*[:\-]\s*(.+)", re.I | re.M),
    "supplier_name": re.compile(r"(?:from|supplier|vendor|seller)\s*[:\-]\s*(.+)", re.I),
    "subtotal": re.compile(r"sub\s*-?\s*total\s*[:\-]?\s*" + AMOUNT, re.I),
    "tax": re.compile(r"(?:tax|vat|gst)(?:\s*\([^)]*\))?(?:\s+amount)?\s*[:\-]?\s*" + AMOUNT, re.I),
    "total": re.compile(r"(?<!sub)(?<!sub )(?:grand\s+total|total\s+due|amount\s+due|total)\s*[:\-]?\s*" + AMOUNT, re.I),
    "currency": re.compile(r"\b(USD|EUR|GBP|JPY|INR|BDT|AUD|CAD|CHF|SGD|AED)\b|([$€£¥₹৳])"),
}


# "<description>  <qty>  <unit price>  <amount>" table rows, e.g. "Laptop stand   2   $34.70   $69.40"
LINE_ROW = re.compile(
    r"^\s*(?P<desc>[A-Za-z][^\n]*?\S)\s{2,}(?P<qty>\d+(?:[.,]\d+)?)\s+"
    r"(?P<price>[$€£¥₹৳]?\s?[\d.,]+\d(?:\s?[A-Z]{3})?)\s+(?P<amount>[$€£¥₹৳]?\s?[\d.,]+\d(?:\s?[A-Z]{3})?)\s*$",
    re.M,
)


def extract_line_items(text: str) -> list[ExtractedLineItem]:
    items = []
    for m in LINE_ROW.finditer(text):
        qty, price, amount = (parse_amount(m.group(k)) for k in ("qty", "price", "amount"))
        if None in (qty, price, amount):
            continue
        items.append(ExtractedLineItem(description=m.group("desc").strip()[:2000], quantity=float(qty),
                                       unit_price=float(price), amount=float(amount)))
    return items


def _first_line_supplier(text: str) -> str | None:
    for line in text.splitlines()[:5]:
        line = line.split("|")[0].strip()  # "Acme Ltd | Invoice INV-1" letterheads
        if len(line) > 2 and not re.search(r"invoice|receipt|page|date|\d{3,}", line, re.I):
            return line[:255]
    return None


def extract_with_rules(pages: list[tuple[int, str]]) -> ExtractionResponse:
    text = "\n".join(t for _, t in pages)
    found: dict[str, object] = {}
    for field, pattern in PATTERNS.items():
        matches = pattern.findall(text)
        if not matches:
            continue
        value = matches[-1] if field == "total" else matches[0]  # the grand total is usually last
        if isinstance(value, tuple):
            value = next((v for v in value if v), None)
        found[field] = value.strip() if isinstance(value, str) else value

    inv = ExtractedInvoice(page_start=pages[0][0], page_end=pages[-1][0])
    conf = FieldConfidence()
    inv.invoice_number = found.get("invoice_number")
    date, ambiguous = parse_date(found.get("invoice_date"))
    inv.invoice_date = date.isoformat() if date else None
    inv.customer_name = (found.get("customer_name") or "").strip()[:255] or None
    inv.supplier_name = found.get("supplier_name") or _first_line_supplier(text)
    inv.currency = normalize_currency(found.get("currency"))
    for field in ("subtotal", "tax", "total"):
        amount = parse_amount(found.get(field))
        setattr(inv, field, float(amount) if amount is not None else None)
    for field in ("invoice_number", "invoice_date", "supplier_name", "customer_name",
                  "subtotal", "tax", "total", "currency"):
        setattr(conf, field, RULE_CONFIDENCE if getattr(inv, field) is not None else 0.0)
    if ambiguous:
        conf.invoice_date = 0.4
    inv.line_items = extract_line_items(text)
    conf.line_items = RULE_CONFIDENCE if inv.line_items else 0.0
    inv.confidence = conf
    inv.notes = "Extracted with the rule-based fallback (no LLM configured); review before approving."
    if inv.invoice_number is None and inv.total is None:
        return ExtractionResponse(invoices=[])
    return ExtractionResponse(invoices=[inv])
