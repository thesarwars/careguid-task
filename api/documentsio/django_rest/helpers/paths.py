import uuid
from pathlib import Path

from django.utils import timezone

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".xlsx", ".xls", ".csv"}


def safe_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    return ext if ext in ALLOWED_EXTENSIONS else ""


def storage_path_for(instance, filename: str) -> str:
    """documents/<yyyy>/<mm>/<uuid><ext> — client filenames never reach the filesystem."""
    now = timezone.now()
    return f"documents/{now:%Y}/{now:%m}/{uuid.uuid4().hex}{safe_extension(filename)}"
