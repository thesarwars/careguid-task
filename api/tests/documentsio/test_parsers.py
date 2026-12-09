import pandas as pd
import pytest

from documentsio.choices import PageSource
from documentsio.django_rest.helpers.errors import (
    CorruptedFileError,
    EmptyDocumentError,
    EncryptedFileError,
)
from documentsio.django_rest.helpers.image_parser import parse_image
from documentsio.django_rest.helpers.pdf_parser import parse_pdf
from documentsio.django_rest.helpers.spreadsheet_parser import parse_csv, parse_excel
from tests.conftest import INVOICE_TEXT, make_pdf, make_png, make_xlsx, requires_tesseract


def write(tmp_path, name, data: bytes) -> str:
    path = tmp_path / name
    path.write_bytes(data)
    return str(path)


# --- PDF -------------------------------------------------------------------
def test_digital_pdf_multi_page_uses_text_layer(tmp_path):
    path = write(tmp_path, "a.pdf", make_pdf([INVOICE_TEXT, "Page two text " * 5, "Page three " * 5]))
    pages = list(parse_pdf(path))
    assert [p.page_number for p in pages] == [1, 2, 3]
    assert all(p.source == PageSource.TEXT_LAYER for p in pages)
    assert "INV-2024-001" in pages[0].text


def test_pdf_page_range(tmp_path):
    path = write(tmp_path, "a.pdf", make_pdf([f"page {i} " * 10 for i in range(1, 6)]))
    assert [p.page_number for p in parse_pdf(path, start=2, end=4)] == [2, 3, 4]


def test_corrupted_pdf(tmp_path):
    with pytest.raises(CorruptedFileError):
        list(parse_pdf(write(tmp_path, "bad.pdf", b"%PDF-1.4\n garbage")))


def test_encrypted_pdf(tmp_path):
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret")
    path = str(tmp_path / "enc.pdf")
    doc.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="pw")
    with pytest.raises(EncryptedFileError):
        list(parse_pdf(path))


@requires_tesseract
def test_scanned_pdf_page_falls_back_to_ocr(tmp_path):
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=make_png("INVOICE 98765 TOTAL 42.00", size=(1700, 2200)))
    path = str(tmp_path / "scan.pdf")
    doc.save(path)
    pages = list(parse_pdf(path))
    assert pages[0].source == PageSource.OCR
    assert "98765" in pages[0].text
    assert pages[0].ocr_confidence is not None


# --- Images ----------------------------------------------------------------
def test_corrupted_image(tmp_path):
    with pytest.raises(CorruptedFileError):
        list(parse_image(write(tmp_path, "bad.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)))


@requires_tesseract
def test_png_ocr(tmp_path):
    pages = list(parse_image(write(tmp_path, "inv.png", make_png("INVOICE 55501"))))
    assert "55501" in pages[0].text


@requires_tesseract
def test_multi_frame_tiff(tmp_path):
    import io

    from PIL import Image

    frames = [Image.open(io.BytesIO(make_png(f"PAGE {n}000"))) for n in (1, 2)]
    path = str(tmp_path / "multi.tiff")
    frames[0].save(path, save_all=True, append_images=frames[1:])
    pages = list(parse_image(path))
    assert len(pages) == 2


# --- Spreadsheets ----------------------------------------------------------
def test_xlsx_multiple_sheets_with_header_detection(tmp_path):
    jan = pd.DataFrame({"Invoice No": ["A1", "A2"], "Total": [10.5, 20]})
    feb = pd.DataFrame({"Invoice No": ["B1"], "Total": [7]})
    path = write(tmp_path, "book.xlsx", make_xlsx({"Jan": jan, "Feb": feb, "Empty": pd.DataFrame()}))
    pages = list(parse_excel(path, ".xlsx"))
    assert [p.sheet_name for p in pages] == ["Jan", "Feb", "Empty"]
    assert pages[0].table["columns"] == ["Invoice No", "Total"]
    assert pages[0].table["rows"] == [["A1", 10.5], ["A2", 20]]
    assert pages[2].warnings == ["sheet is empty"]


def test_xlsx_with_title_rows_above_header(tmp_path):
    frame = pd.DataFrame(
        [["Invoice register", None], [None, None], ["Number", "Amount"], ["X1", 5], ["X2", 6]]
    )
    path = tmp_path / "t.xlsx"
    frame.to_excel(path, header=False, index=False)
    page = next(parse_excel(str(path), ".xlsx"))
    assert page.table["columns"] == ["Number", "Amount"]
    assert page.table["preamble"] == [["Invoice register"]]
    assert len(page.table["rows"]) == 2


def test_all_empty_workbook(tmp_path):
    path = write(tmp_path, "e.xlsx", make_xlsx({"A": pd.DataFrame()}))
    with pytest.raises(EmptyDocumentError):
        list(parse_excel(path, ".xlsx"))


def test_corrupted_xlsx(tmp_path):
    with pytest.raises(CorruptedFileError):
        list(parse_excel(write(tmp_path, "bad.xlsx", b"PK\x03\x04broken"), ".xlsx"))


def test_csv_semicolon_and_cp1252(tmp_path):
    path = write(tmp_path, "x.csv", "Invoice;Supplier;Total\nX1;Café Ltd;12,50\n".encode("cp1252"))
    page = next(parse_csv(path))
    assert page.table["columns"] == ["Invoice", "Supplier", "Total"]
    assert page.table["rows"] == [["X1", "Café Ltd", "12,50"]]


def test_csv_utf8_bom(tmp_path):
    page = next(parse_csv(write(tmp_path, "b.csv", b"\xef\xbb\xbfa,b\n1,2\n")))
    assert page.table["columns"] == ["a", "b"]


def test_csv_header_only_is_empty(tmp_path):
    with pytest.raises(EmptyDocumentError):
        list(parse_csv(write(tmp_path, "h.csv", b"a,b,c\n")))


def test_preamble_rows_with_blank_cells_are_json_safe():
    import json

    import pandas as pd

    from documentsio.django_rest.helpers.spreadsheet_parser import frame_to_table

    frame = pd.DataFrame(
        [["AP export", None, None], [None, None, None], ["Invoice No", "Vendor", "Total"], ["INV-1", "Acme", 10.5]]
    )
    table = frame_to_table(frame)
    assert table["preamble"] == [["AP export"]]
    assert table["columns"] == ["Invoice No", "Vendor", "Total"]
    json.dumps(table, allow_nan=False)  # raises if NaN leaked through


def test_tesseract_is_single_threaded_per_worker():
    """Concurrent OCR workers must not oversubscribe the CPU with OpenMP threads."""
    import os

    from documentsio.django_rest.helpers import ocr  # noqa: F401  (import sets the limit)

    assert os.environ.get("OMP_THREAD_LIMIT") == "1"
