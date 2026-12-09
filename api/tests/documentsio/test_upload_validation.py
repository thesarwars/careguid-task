import pytest

from documentsio.choices import FileType
from documentsio.django_rest.helpers.errors import CorruptedFileError, UnsupportedFileError
from documentsio.django_rest.helpers.upload_validation import OLE2_MAGIC, detect_bytes
from tests.conftest import make_pdf, make_png, make_xlsx

import pandas as pd


def test_detects_pdf():
    assert detect_bytes(make_pdf(["hello"]), "a.pdf").file_type == FileType.PDF


def test_detects_png_and_uppercase_extension():
    assert detect_bytes(make_png(), "SCAN.PNG").file_type == FileType.IMAGE


def test_detects_xlsx():
    data = make_xlsx({"S": pd.DataFrame({"a": [1]})})
    assert detect_bytes(data, "book.xlsx").file_type == FileType.SPREADSHEET


def test_detects_xls_by_ole2_signature():
    assert detect_bytes(OLE2_MAGIC + b"\x00" * 600, "old.xls").mime_type == "application/vnd.ms-excel"


def test_xlsx_content_with_xls_extension_is_rejected():
    data = make_xlsx({"S": pd.DataFrame({"a": [1]})})
    with pytest.raises(UnsupportedFileError):
        detect_bytes(data, "book.xls")


def test_csv_plain_text_accepted():
    assert detect_bytes(b"a,b\n1,2\n", "x.csv").file_type == FileType.CSV


def test_csv_with_binary_content_rejected():
    with pytest.raises(UnsupportedFileError):
        detect_bytes(make_pdf(["x"]), "x.csv")


def test_extension_content_mismatch_rejected():
    with pytest.raises(UnsupportedFileError, match="does not match"):
        detect_bytes(make_pdf(["x"]), "photo.png")


@pytest.mark.parametrize("name", ["evil.exe", "script.js", "noext"])
def test_disallowed_extensions(name):
    with pytest.raises(UnsupportedFileError):
        detect_bytes(b"MZ\x90\x00", name)


def test_empty_file_rejected():
    with pytest.raises(CorruptedFileError):
        detect_bytes(b"", "a.pdf")


def test_garbage_with_pdf_extension_is_corrupted():
    with pytest.raises(CorruptedFileError):
        detect_bytes(b"this is not a pdf at all", "a.pdf")


def test_damaged_zip_is_corrupted():
    with pytest.raises(CorruptedFileError):
        detect_bytes(b"PK\x03\x04" + b"\x00" * 100, "a.xlsx")


def test_size_limit(settings):
    settings.UPLOAD_MAX_FILE_MB = 0
    with pytest.raises(UnsupportedFileError, match="limit"):
        detect_bytes(make_pdf(["x"]), "a.pdf")
