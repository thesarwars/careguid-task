"""OCR for JPG / PNG / TIFF (including multi-page TIFF)."""

from collections.abc import Iterator

from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from documentsio.choices import PageSource

from .errors import CorruptedFileError, EmptyDocumentError
from .ocr import ocr_image
from .types import ParsedPage

Image.MAX_IMAGE_PIXELS = 120_000_000  # decompression-bomb guard
MAX_FRAMES = 2000


def _open(path: str) -> Image.Image:
    try:
        img = Image.open(path)
        img.verify()  # detects truncated / damaged files
        return Image.open(path)  # verify() invalidates the handle; reopen
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise CorruptedFileError("The image is damaged or in an unreadable format.") from exc


def frame_count(path: str) -> int:
    with _open(path) as img:
        return getattr(img, "n_frames", 1)


def parse_image(path: str) -> Iterator[ParsedPage]:
    with _open(path) as img:
        found = False
        for index, frame in enumerate(ImageSequence.Iterator(img), start=1):
            if index > MAX_FRAMES:
                break
            found = True
            try:
                frame = ImageOps.exif_transpose(frame.copy())
                result = ocr_image(frame)
            except OSError as exc:  # truncated frame inside an otherwise valid TIFF
                yield ParsedPage(index, "", PageSource.OCR, warnings=[f"frame unreadable: {exc}"])
                continue
            warnings = ["low OCR confidence"] if result.confidence < 60 else []
            yield ParsedPage(
                index, result.text, PageSource.OCR, ocr_confidence=result.confidence, warnings=warnings
            )
        if not found:
            raise EmptyDocumentError("The image contains no frames.")
