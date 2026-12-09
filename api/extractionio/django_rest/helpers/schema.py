"""Extraction contract shared by the LLM, the spreadsheet mapper and the database layer.

Every field is nullable: when a value is absent or uncertain the extractor must return null
instead of guessing. Confidence is reported per field (0..1).
"""

from pydantic import BaseModel, Field

HEADER_FIELDS = (
    "invoice_number",
    "invoice_date",
    "supplier_name",
    "customer_name",
    "subtotal",
    "tax",
    "total",
    "currency",
)


class FieldConfidence(BaseModel):
    invoice_number: float = 0.0
    invoice_date: float = 0.0
    supplier_name: float = 0.0
    customer_name: float = 0.0
    subtotal: float = 0.0
    tax: float = 0.0
    total: float = 0.0
    currency: float = 0.0
    line_items: float = 0.0


class ExtractedLineItem(BaseModel):
    description: str | None = None
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None


class ExtractedInvoice(BaseModel):
    page_start: int | None = None
    page_end: int | None = None
    invoice_number: str | None = None
    invoice_date: str | None = Field(default=None, description="ISO 8601 YYYY-MM-DD")
    supplier_name: str | None = None
    customer_name: str | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    currency: str | None = Field(default=None, description="ISO 4217 code")
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    confidence: FieldConfidence = Field(default_factory=FieldConfidence)
    notes: str | None = None


class ExtractionResponse(BaseModel):
    invoices: list[ExtractedInvoice] = Field(default_factory=list)


# --- JSON schema for structured outputs (strict: every key required, nulls explicit) -------------
def _nullable(kind: str) -> dict:
    return {"type": [kind, "null"]}


_NUMBER = _nullable("number")
_CONF = {"type": "number"}

LINE_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "description": _nullable("string"),
        "quantity": _NUMBER,
        "unit_price": _NUMBER,
        "amount": _NUMBER,
    },
    "required": ["description", "quantity", "unit_price", "amount"],
    "additionalProperties": False,
}

CONFIDENCE_KEYS = list(FieldConfidence.model_fields)

INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "page_start": _nullable("integer"),
        "page_end": _nullable("integer"),
        "invoice_number": _nullable("string"),
        "invoice_date": _nullable("string"),
        "supplier_name": _nullable("string"),
        "customer_name": _nullable("string"),
        "subtotal": _NUMBER,
        "tax": _NUMBER,
        "total": _NUMBER,
        "currency": _nullable("string"),
        "line_items": {"type": "array", "items": LINE_ITEM_SCHEMA},
        "confidence": {
            "type": "object",
            "properties": {k: _CONF for k in CONFIDENCE_KEYS},
            "required": CONFIDENCE_KEYS,
            "additionalProperties": False,
        },
        "notes": _nullable("string"),
    },
    "required": [
        "page_start", "page_end", *HEADER_FIELDS, "line_items", "confidence", "notes",
    ],
    "additionalProperties": False,
}

EXTRACTION_JSON_SCHEMA = {
    "type": "object",
    "properties": {"invoices": {"type": "array", "items": INVOICE_SCHEMA}},
    "required": ["invoices"],
    "additionalProperties": False,
}
