"""Tesseract OCR with confidence scores and a stronger second pass for low-quality inputs."""

import logging
import os
import shutil
from dataclasses import dataclass

import pytesseract
from django.conf import settings
from PIL import Image

from .errors import OCRUnavailableError
from .image_preprocess import preprocess

logger = logging.getLogger(__name__)

# Parallelism comes from Celery worker processes. Tesseract's OpenMP would otherwise start one
# thread per core in every process; 4 workers on 4 cores then thrash (measured: 402 s vs 2.8 s
# for 4 concurrent pages). The tesseract subprocess inherits this environment variable.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

LOW_CONFIDENCE = 60.0
TESSERACT_CONFIG = "--oem 1 --psm 3 -c preserve_interword_spaces=1"


@dataclass
class OCRResult:
    text: str
    confidence: float  # mean word confidence 0-100
    aggressive: bool = False


def ensure_tesseract() -> None:
    cmd = settings.TESSERACT_CMD
    if shutil.which(cmd) is None:
        raise OCRUnavailableError(
            "OCR engine (tesseract) is not installed on the worker; scanned pages cannot be read."
        )
    pytesseract.pytesseract.tesseract_cmd = cmd


def _run(img: Image.Image) -> OCRResult:
    data = pytesseract.image_to_data(
        img, lang=settings.OCR_LANG, config=TESSERACT_CONFIG, output_type=pytesseract.Output.DICT
    )
    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    for i, word in enumerate(data["text"]):
        word = (word or "").strip()
        conf = float(data["conf"][i])
        if not word or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        confidences.append(conf)
    text = "\n".join(" ".join(words) for _, words in sorted(lines.items()))
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    return OCRResult(text=text, confidence=round(mean, 2))


def ocr_image(img: Image.Image) -> OCRResult:
    """OCR an image; retry with aggressive clean-up when the first pass is poor."""
    ensure_tesseract()
    first = _run(preprocess(img))
    if first.confidence >= LOW_CONFIDENCE and len(first.text) > 20:
        return first
    second = _run(preprocess(img, aggressive=True))
    second.aggressive = True
    best = second if second.confidence > first.confidence else first
    logger.debug("OCR retry: first=%.1f second=%.1f", first.confidence, second.confidence)
    return best
