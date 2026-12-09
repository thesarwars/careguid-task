from django.db import models


class ReviewStatus(models.TextChoices):
    PENDING = "pending", "Pending validation"
    AUTO_APPROVED = "auto_approved", "Auto-approved"
    NEEDS_REVIEW = "needs_review", "Needs manual review"
    APPROVED = "approved", "Approved by reviewer"
    REJECTED = "rejected", "Rejected by reviewer"


class ExtractionMethod(models.TextChoices):
    LLM = "llm", "LLM"
    COLUMN_MAPPING = "column_mapping", "Spreadsheet column mapping"
    RULES = "rules", "Rule-based fallback"
    MANUAL = "manual", "Manual entry"


# Header fields that can be corrected through the API (line items have their own endpoint).
CORRECTABLE_FIELDS = (
    "invoice_number",
    "invoice_date",
    "supplier_name",
    "customer_name",
    "subtotal",
    "tax",
    "total",
    "currency",
)
