"""Validate uploads by their actual bytes, not by the extension or the client's Content-Type."""

import io
import zipfile
from dataclasses import dataclass
from typing import BinaryIO

from django.conf import settings

from documentsio.choices import FileType

from .errors import CorruptedFileError, UnsupportedFileError
from .paths import safe_extension

EXTENSION_TYPES = {
    ".pdf": FileType.PDF,
    ".jpg": FileType.IMAGE,
    ".jpeg": FileType.IMAGE,
    ".png": FileType.IMAGE,
    ".tif": FileType.IMAGE,
    ".tiff": FileType.IMAGE,
    ".xlsx": FileType.SPREADSHEET,
    ".xls": FileType.SPREADSHEET,
    ".csv": FileType.CSV,
}

OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


@dataclass(frozen=True)
class DetectedFile:
    file_type: FileType
    mime_type: str
    extension: str


def _sniff(head: bytes, fileobj: BinaryIO) -> tuple[FileType, str] | None:
    if b"%PDF-" in head[:1024]:
        return FileType.PDF, "application/pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return FileType.IMAGE, "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return FileType.IMAGE, "image/jpeg"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return FileType.IMAGE, "image/tiff"
    if head.startswith(OLE2_MAGIC):
        return FileType.SPREADSHEET, "application/vnd.ms-excel"
    if head.startswith(b"PK\x03\x04"):
        try:
            fileobj.seek(0)
            with zipfile.ZipFile(fileobj) as zf:
                names = zf.namelist()
        except zipfile.BadZipFile as exc:
            raise CorruptedFileError("The spreadsheet archive is damaged and cannot be opened.") from exc
        finally:
            fileobj.seek(0)
        if any(n.startswith("xl/") for n in names):
            return (
                FileType.SPREADSHEET,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        return None
    return None


def _looks_like_text(head: bytes) -> bool:
    if not head.strip():
        return False
    if b"\x00" in head:
        # UTF-16 CSVs contain NULs; accept them only with a BOM.
        return head.startswith((b"\xff\xfe", b"\xfe\xff"))
    try:
        head.decode("utf-8")
        return True
    except UnicodeDecodeError:
        # Legacy encodings (cp1252, latin-1) — reject only if it is mostly control bytes.
        control = sum(1 for b in head if b < 9 or 13 < b < 32)
        return control / max(len(head), 1) < 0.05


def detect_file(fileobj: BinaryIO, filename: str, size: int) -> DetectedFile:
    """Return the verified file type or raise UnsupportedFileError / CorruptedFileError."""
    max_bytes = settings.UPLOAD_MAX_FILE_MB * 1024 * 1024
    if size <= 0:
        raise CorruptedFileError("The file is empty.")
    if size > max_bytes:
        raise UnsupportedFileError(f"File exceeds the {settings.UPLOAD_MAX_FILE_MB} MB limit.")

    ext = safe_extension(filename)
    if not ext:
        raise UnsupportedFileError(
            "Unsupported file type. Allowed: PDF, JPG, PNG, TIFF, XLSX, XLS, CSV."
        )

    fileobj.seek(0)
    head = fileobj.read(8192)
    fileobj.seek(0)

    sniffed = _sniff(head, fileobj)
    expected = EXTENSION_TYPES[ext]

    if expected == FileType.CSV:
        if sniffed is not None or not _looks_like_text(head):
            raise UnsupportedFileError("The .csv file does not contain plain text.")
        return DetectedFile(FileType.CSV, "text/csv", ext)

    if sniffed is None:
        raise CorruptedFileError(
            f"The file content does not match a valid {ext.lstrip('.').upper()} file."
        )
    file_type, mime = sniffed
    if file_type != expected:
        raise UnsupportedFileError(
            f"The file extension {ext} does not match its content ({mime})."
        )
    is_ole2 = mime == "application/vnd.ms-excel"
    if (ext == ".xls" and not is_ole2) or (ext == ".xlsx" and is_ole2):
        raise UnsupportedFileError(f"The file extension {ext} does not match its content ({mime}).")
    return DetectedFile(file_type, mime, ext)


def detect_bytes(data: bytes, filename: str) -> DetectedFile:
    return detect_file(io.BytesIO(data), filename, len(data))
