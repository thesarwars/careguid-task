"""Turn loosely formatted values (from OCR, spreadsheets or the LLM) into typed values."""

import datetime as dt
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

ISO_CURRENCIES = {
    "USD", "EUR", "GBP", "JPY", "CNY", "INR", "BDT", "AUD", "CAD", "CHF", "SEK", "NOK", "DKK",
    "SGD", "HKD", "NZD", "ZAR", "AED", "SAR", "PKR", "LKR", "MYR", "THB", "IDR", "PHP", "KRW",
    "BRL", "MXN", "PLN", "CZK", "HUF", "TRY", "RUB", "ILS", "EGP", "NGN", "KES", "QAR", "KWD",
}
SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR", "৳": "BDT"}
QUANT = Decimal("0.0001")


def parse_amount(value) -> Decimal | None:
    """'1.234,56' / '$1,234.56' / '(12.00)' / 1234.5 -> Decimal; None when not a clean number."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
        except InvalidOperation:
            return None
        return d.quantize(QUANT, rounding=ROUND_HALF_UP) if d.is_finite() else None
    text = str(value).strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")") or text.startswith("-") or text.endswith("-")
    cleaned = re.sub(r"[^\d,.\-]", "", text).strip("-")
    if not cleaned or not re.search(r"\d", cleaned):
        return None
    if "," in cleaned and "." in cleaned:
        # whichever separator comes last is the decimal separator
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        head, _, tail = cleaned.rpartition(",")
        # "12,50" -> decimal comma; "1,234" / "1,234,567" -> thousands
        cleaned = f"{head.replace(',', '')}.{tail}" if len(tail) != 3 else cleaned.replace(",", "")
    elif cleaned.count(".") > 1:
        head, _, tail = cleaned.rpartition(".")
        cleaned = f"{head.replace('.', '')}.{tail}" if len(tail) != 3 else cleaned.replace(".", "")
    try:
        d = Decimal(cleaned)
    except InvalidOperation:
        return None
    return (-d if negative else d).quantize(QUANT, rounding=ROUND_HALF_UP)


DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y", "%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y",
                "%B %d %Y", "%b %d %Y", "%d-%b-%Y", "%d-%B-%Y", "%Y%m%d")


def parse_date(value) -> tuple[dt.date | None, bool]:
    """Return (date, ambiguous). Ambiguous = day/month order cannot be determined."""
    if value is None:
        return None, False
    if isinstance(value, dt.datetime):
        return value.date(), False
    if isinstance(value, dt.date):
        return value, False
    text = str(value).strip()
    if not text:
        return None, False
    text = re.sub(r"T.*$", "", text) if re.match(r"\d{4}-\d{2}-\d{2}T", text) else text
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date(), False
        except ValueError:
            continue
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", text)
    if m:
        a, b, year = int(m[1]), int(m[2]), int(m[3])
        year += 2000 if year < 100 else 0
        try:
            if a > 12:
                return dt.date(year, b, a), False  # day first
            if b > 12:
                return dt.date(year, a, b), False  # month first
            return dt.date(year, b, a), a != b  # assume day-first, flag ambiguity
        except ValueError:
            return None, False
    return None, False


def normalize_currency(value) -> str | None:
    if not value:
        return None
    text = str(value).strip().upper()
    if text in ISO_CURRENCIES:
        return text
    for symbol, code in SYMBOLS.items():
        if symbol in str(value):
            return code
    letters = re.sub(r"[^A-Z]", "", text)
    return letters if letters in ISO_CURRENCIES else None


def clean_text(value, max_len: int = 255) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text[:max_len] or None
