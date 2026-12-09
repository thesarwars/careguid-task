from django.db import models


class IssueSeverity(models.TextChoices):
    ERROR = "error", "Error"  # forces manual review
    WARNING = "warning", "Warning"  # forces manual review
    INFO = "info", "Info"  # informational only


class RuleCode(models.TextChoices):
    MISSING_FIELD = "missing_field", "Required field missing"
    INVALID_NUMBER = "invalid_number", "Invalid numeric value"
    NEGATIVE_AMOUNT = "negative_amount", "Negative amount"
    INVALID_DATE = "invalid_date", "Invalid or implausible date"
    INVALID_CURRENCY = "invalid_currency", "Unknown currency code"
    LINE_ITEMS_MISMATCH = "line_items_mismatch", "Line items do not sum to subtotal"
    LINE_ITEM_MATH = "line_item_math", "Quantity x unit price does not equal amount"
    TOTAL_MISMATCH = "total_mismatch", "Subtotal + tax does not equal total"
    DUPLICATE_INVOICE = "duplicate_invoice", "Duplicate invoice"
    DUPLICATE_FILE = "duplicate_file", "Same file uploaded before"
    LOW_CONFIDENCE = "low_confidence", "Low extraction confidence"
    LOW_OCR_QUALITY = "low_ocr_quality", "Poor OCR quality"
    NO_INVOICE_FOUND = "no_invoice_found", "No invoice data found"


REVIEW_SEVERITIES = {IssueSeverity.ERROR, IssueSeverity.WARNING}


class CrossVerificationStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    RUNNING = "running", "Running"
    MATCHED = "matched", "All matched"
    MISMATCHED = "mismatched", "Differences found"
    FAILED = "failed", "Failed"


class MatchOutcome(models.TextChoices):
    MATCHED = "matched", "Matched"
    MISMATCHED = "mismatched", "Field differences"
    ONLY_IN_SOURCE = "only_in_source", "Only in source"
    ONLY_IN_TARGET = "only_in_target", "Only in target"
