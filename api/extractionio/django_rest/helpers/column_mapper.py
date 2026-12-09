"""Deterministic extraction for spreadsheets/CSVs whose columns can be mapped to invoice fields.

Cheaper, faster and more accurate than an LLM for tabular data; the LLM is only used when the
columns cannot be recognised.
"""

import re
from collections import OrderedDict

from .normalize import normalize_currency, parse_amount, parse_date
from .schema import ExtractedInvoice, ExtractedLineItem, ExtractionResponse, FieldConfidence

SYNONYMS: dict[str, tuple[str, ...]] = {
    "invoice_number": ("invoice number", "invoice no", "invoice num", "invoice id", "inv no", "inv number",
                       "invoice", "bill no", "bill number", "document number", "doc no", "reference"),
    "invoice_date": ("invoice date", "inv date", "bill date", "document date", "date", "issue date"),
    "supplier_name": ("supplier name", "vendor name", "supplier", "vendor", "seller", "issuer", "from"),
    "customer_name": ("customer name", "client name", "customer", "client", "buyer", "bill to", "sold to"),
    "subtotal": ("subtotal", "sub total", "net amount", "net total", "net", "amount before tax", "taxable amount"),
    "tax": ("tax amount", "vat amount", "gst amount", "sales tax", "tax", "vat", "gst"),
    "total": ("grand total", "invoice total", "total amount", "amount due", "total due", "gross amount",
              "total", "gross"),
    "currency": ("currency", "ccy", "cur", "currency code"),
    "description": ("description", "item description", "item", "product", "service", "details"),
    "quantity": ("quantity", "qty", "units"),
    "unit_price": ("unit price", "price", "rate", "unit cost", "price per unit"),
    "amount": ("line total", "line amount", "ext price", "extended price", "line value"),
}
MAPPED_CONFIDENCE = 0.95


def _norm(label: str) -> str:
    return re.sub(r"[^a-z0-9#]+", " ", str(label).lower()).strip()


def map_columns(columns: list[str]) -> dict[str, int]:
    """field -> column index. Exact synonym matches win over prefix matches; each column used once."""
    normed = [_norm(c) for c in columns]
    mapping: dict[str, int] = {}
    used: set[int] = set()
    for exact in (True, False):
        for field, words in SYNONYMS.items():
            if field in mapping:
                continue
            for word in words:
                for idx, col in enumerate(normed):
                    if idx in used:
                        continue
                    if col == word if exact else (col.startswith(word + " ") or col.endswith(" " + word)):
                        mapping[field] = idx
                        used.add(idx)
                        break
                if field in mapping:
                    break
    # A bare "amount" column is a line amount when rows are line items, otherwise the total.
    if "amount" not in mapping or "total" not in mapping:
        for idx, col in enumerate(normed):
            if idx not in used and col == "amount":
                mapping["amount" if "description" in mapping else "total"] = idx
                used.add(idx)
                break
    return mapping


def _value(row: list, mapping: dict[str, int], field: str):
    idx = mapping.get(field)
    return row[idx] if idx is not None and idx < len(row) else None


def _build_invoice(rows: list[list], mapping: dict[str, int], page: int) -> ExtractedInvoice:
    first = {f: next((_value(r, mapping, f) for r in rows if _value(r, mapping, f) not in (None, "")), None)
             for f in ("invoice_number", "invoice_date", "supplier_name", "customer_name",
                       "subtotal", "tax", "total", "currency")}
    date, ambiguous = parse_date(first["invoice_date"])
    amounts = {f: parse_amount(first[f]) for f in ("subtotal", "tax", "total")}
    conf = FieldConfidence()
    inv = ExtractedInvoice(page_start=page, page_end=page)
    inv.invoice_number = str(first["invoice_number"]).strip() if first["invoice_number"] is not None else None
    inv.invoice_date = date.isoformat() if date else None
    inv.supplier_name = str(first["supplier_name"]).strip() if first["supplier_name"] else None
    inv.customer_name = str(first["customer_name"]).strip() if first["customer_name"] else None
    inv.currency = normalize_currency(first["currency"])
    for f, v in amounts.items():
        setattr(inv, f, float(v) if v is not None else None)
    for f in ("invoice_number", "supplier_name", "customer_name", "currency", "subtotal", "tax", "total"):
        setattr(conf, f, MAPPED_CONFIDENCE if getattr(inv, f) is not None else 0.0)
    conf.invoice_date = (0.5 if ambiguous else MAPPED_CONFIDENCE) if date else 0.0
    if ambiguous:
        inv.notes = f"Date '{first['invoice_date']}' is ambiguous (day/month order)."

    if any(f in mapping for f in ("description", "quantity", "unit_price", "amount")):
        for row in rows:
            item = ExtractedLineItem(
                description=str(_value(row, mapping, "description")) if _value(row, mapping, "description") else None,
                quantity=_float(_value(row, mapping, "quantity")),
                unit_price=_float(_value(row, mapping, "unit_price")),
                amount=_float(_value(row, mapping, "amount")),
            )
            if any(v is not None for v in item.model_dump().values()):
                inv.line_items.append(item)
        conf.line_items = MAPPED_CONFIDENCE if inv.line_items else 0.0
    inv.confidence = conf
    return inv


def _float(value) -> float | None:
    d = parse_amount(value)
    return float(d) if d is not None else None


def extract_from_table(table: dict, page_number: int) -> ExtractionResponse | None:
    """Return invoices when the sheet is a recognisable invoice register, else None."""
    columns, rows = table.get("columns") or [], table.get("rows") or []
    mapping = map_columns(columns)
    if "invoice_number" not in mapping or not ({"total", "subtotal", "amount"} & mapping.keys()):
        return None
    groups: OrderedDict[str, list[list]] = OrderedDict()
    for row in rows:
        number = _value(row, mapping, "invoice_number")
        if number in (None, ""):
            continue  # totals rows, blank separators
        groups.setdefault(str(number).strip(), []).append(row)
    if not groups:
        return None
    return ExtractionResponse(invoices=[_build_invoice(g, mapping, page_number) for g in groups.values()])
