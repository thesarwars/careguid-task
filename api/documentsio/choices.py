from django.db import models


class FileType(models.TextChoices):
    PDF = "pdf", "PDF"
    IMAGE = "image", "Image"
    SPREADSHEET = "spreadsheet", "Spreadsheet (XLSX/XLS)"
    CSV = "csv", "CSV"


class DocumentStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    PARSING = "parsing", "Parsing / OCR"
    EXTRACTING = "extracting", "AI extraction"
    VALIDATING = "validating", "Validating"
    COMPLETED = "completed", "Completed"
    NEEDS_REVIEW = "needs_review", "Needs review"
    FAILED = "failed", "Failed"


TERMINAL_STATUSES = {DocumentStatus.COMPLETED, DocumentStatus.NEEDS_REVIEW, DocumentStatus.FAILED}


class ProcessingStage(models.TextChoices):
    UPLOAD = "upload", "Upload"
    PARSING = "parsing", "Parsing"
    OCR = "ocr", "OCR"
    EXTRACTION = "extraction", "Extraction"
    VALIDATION = "validation", "Validation"
    EMBEDDING = "embedding", "Embedding"
    CORRECTION = "correction", "Manual correction"
    REPROCESS = "reprocess", "Reprocess"


class EventLevel(models.TextChoices):
    INFO = "info", "Info"
    WARNING = "warning", "Warning"
    ERROR = "error", "Error"


class PageSource(models.TextChoices):
    TEXT_LAYER = "text_layer", "Digital text layer"
    OCR = "ocr", "OCR"
    SHEET = "sheet", "Spreadsheet sheet"
