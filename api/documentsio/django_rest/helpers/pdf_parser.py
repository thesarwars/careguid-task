"""Digital PDF text extraction with per-page OCR fallback for scanned pages.

Pages are yielded one at a time so 1000+ page PDFs never sit fully in memory, and a
page range can be given so large documents can be split across workers.
"""

import logging
from collections.abc import Iterator

import pymupdf
from django.conf import settings
from PIL import Image

from documentsio.choices import PageSource

from .errors import CorruptedFileError, EmptyDocumentError, EncryptedFileError
from .ocr import ocr_image
from .types import ParsedPage

logger = logging.getLogger(__name__)

MIN_TEXT_CHARS = 30  # fewer real characters than this => treat as scanned
IMAGE_COVERAGE_OCR = 0.6  # page mostly covered by an image with little text => scanned
MAX_RENDER_PIXELS = 40_000_000


def open_pdf(path: str) -> pymupdf.Document:
    try:
        doc = pymupdf.open(path, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise CorruptedFileError("The PDF is damaged or not a valid PDF file.") from exc
    if doc.needs_pass and not doc.authenticate(""):
        doc.close()
        raise EncryptedFileError("The PDF is password-protected and cannot be read.")
    if doc.page_count == 0:
        doc.close()
        raise EmptyDocumentError("The PDF has no pages.")
    return doc


def page_count(path: str) -> int:
    with open_pdf(path) as doc:
        return doc.page_count


def _image_coverage(page: pymupdf.Page) -> float:
    area = abs(page.rect)
    if not area:
        return 0.0
    covered = 0.0
    for info in page.get_image_info():
        covered += abs(pymupdf.Rect(info["bbox"]) & page.rect)
    return min(covered / area, 1.0)


def needs_ocr(page: pymupdf.Page, text: str) -> bool:
    chars = len("".join(text.split()))
    if chars < MIN_TEXT_CHARS:
        return True
    return chars < 200 and _image_coverage(page) > IMAGE_COVERAGE_OCR


def render_page(page: pymupdf.Page, dpi: int | None = None) -> Image.Image:
    dpi = dpi or settings.OCR_DPI
    rect = page.rect
    # Keep huge pages (posters, A0 scans) within a sane pixel budget.
    pixels = (rect.width / 72 * dpi) * (rect.height / 72 * dpi)
    if pixels > MAX_RENDER_PIXELS:
        dpi = int(dpi * (MAX_RENDER_PIXELS / pixels) ** 0.5)
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def parse_pdf(path: str, start: int = 1, end: int | None = None) -> Iterator[ParsedPage]:
    """Yield pages `start..end` (1-based, inclusive)."""
    with open_pdf(path) as doc:
        last = min(end or doc.page_count, doc.page_count)
        for number in range(start, last + 1):
            try:
                page = doc.load_page(number - 1)
                text = page.get_text("text", sort=True) or ""
                if not needs_ocr(page, text):
                    yield ParsedPage(number, text.strip(), PageSource.TEXT_LAYER)
                    continue
                result = ocr_image(render_page(page))
                warnings = ["low OCR confidence"] if result.confidence < 60 else []
                # Keep any digital text that existed alongside the OCR output.
                combined = result.text if len(result.text) >= len(text.strip()) else text.strip()
                yield ParsedPage(
                    number, combined, PageSource.OCR, ocr_confidence=result.confidence, warnings=warnings
                )
            except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
                logger.warning("PDF page %s unreadable: %s", number, exc)
                yield ParsedPage(number, "", PageSource.TEXT_LAYER, warnings=[f"page unreadable: {exc}"])
