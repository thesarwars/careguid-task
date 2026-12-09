"""Single entry point: route a stored file to the right parser."""

from collections.abc import Iterator
from pathlib import Path

from documentsio.choices import FileType

from .errors import UnsupportedFileError
from .image_parser import parse_image
from .pdf_parser import parse_pdf
from .spreadsheet_parser import parse_csv, parse_excel
from .types import ParsedPage


def parse_file(path: str, file_type: str) -> Iterator[ParsedPage]:
    if file_type == FileType.PDF:
        return parse_pdf(path)
    if file_type == FileType.IMAGE:
        return parse_image(path)
    if file_type == FileType.SPREADSHEET:
        return parse_excel(path, Path(path).suffix.lower())
    if file_type == FileType.CSV:
        return parse_csv(path)
    raise UnsupportedFileError(f"No parser for file type '{file_type}'.")
