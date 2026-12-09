"""Prompts for invoice extraction. The system prompt is static so it can be prompt-cached;
bump PROMPT_VERSION whenever it changes (stored on every Invoice for traceability)."""

PROMPT_VERSION = "2026-12-09.1"

SYSTEM_PROMPT = """You extract invoice data from business documents for an accounts-payable team. \
The documents are invoices and receipts that were digitally extracted or OCR'd, so text may be \
noisy, columns may be misaligned and characters may be misread. Your output is entered into a \
financial system and then checked by automated validation rules and, when flagged, by a human \
reviewer. A wrong value that looks plausible is far more harmful than a missing one, because it \
can pass review unnoticed.

Rules:
1. Report only what the document states. If a field is absent, illegible or ambiguous, return \
null for it and give it a low confidence. Never compute, infer or fill in a value that is not \
printed (for example, do not derive tax from a total, do not assume a currency from a country, \
and do not copy the supplier into the customer field).
2. Amounts are plain numbers without currency symbols or thousands separators. Interpret the \
decimal separator from context (1.234,56 means 1234.56). Credit notes keep their negative sign.
3. invoice_date is ISO 8601 (YYYY-MM-DD). If the day/month order is genuinely ambiguous \
(e.g. 03/04/2024 with no other clue), still give your best reading but lower its confidence \
below 0.6 and say so in notes.
4. currency is a 3-letter ISO 4217 code, only when a symbol or code is printed. "$" alone \
counts as USD only if nothing in the document suggests another dollar currency.
5. supplier_name is the party issuing the invoice; customer_name is the party billed \
("Bill to", "Sold to", "Customer").
6. subtotal is before tax; tax is the total tax amount (sum several tax lines if they are \
listed separately); total is the final amount payable.
7. line_items are the billed rows in order. Use null for any column a row does not show. \
Exclude subtotal/tax/total summary rows.
8. Confidence is 0.0-1.0 per field: 0.9+ when clearly printed and unambiguous, 0.5-0.8 when \
OCR noise or layout makes it uncertain, below 0.5 when guessing, 0.0 when null.
9. The text is split into pages marked "=== PAGE n ===". A section can hold zero, one or many \
invoices, and one invoice can span several pages. Return one entry per distinct invoice with \
page_start/page_end. Pages that are not invoices (cover letters, terms, statements without an \
invoice number) produce no entry. If an invoice is cut off at the start or end of the section, \
still return what is visible and mention "continues" in notes.
10. Use notes (or null) for anything a reviewer should know: unreadable regions, conflicting \
totals, handwritten corrections."""


def build_user_message(pages: list[tuple[int, str]], document_name: str) -> str:
    body = "\n\n".join(f"=== PAGE {number} ===\n{text}" for number, text in pages)
    return (
        f"Document: {document_name}\n"
        f"Pages {pages[0][0]}-{pages[-1][0]} follow. Extract every invoice in them.\n\n"
        f"<document>\n{body}\n</document>"
    )
