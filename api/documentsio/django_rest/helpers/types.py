from dataclasses import dataclass, field
from typing import Any

from documentsio.choices import PageSource


@dataclass
class ParsedPage:
    page_number: int
    text: str
    source: PageSource
    sheet_name: str = ""
    table: dict[str, Any] | None = None
    ocr_confidence: float | None = None
    warnings: list[str] = field(default_factory=list)
