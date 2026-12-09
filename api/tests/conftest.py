import io
import shutil

import pandas as pd
import pytest
from django.contrib.auth import get_user_model
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from rest_framework.test import APIClient

HAS_TESSERACT = shutil.which("tesseract") is not None
requires_tesseract = pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract binary not installed")


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("alice", password="pw-123456")


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user("bob", password="pw-123456")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def make_pdf(pages: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for text in pages:
        y = 800
        for line in text.splitlines():
            c.drawString(60, y, line)
            y -= 16
        c.showPage()
    c.save()
    return buf.getvalue()


def make_xlsx(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
    return buf.getvalue()


def make_png(text: str = "INVOICE 123", size=(1200, 400)) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=48)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((40, 150), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


INVOICE_TEXT = """ACME SUPPLIES LTD
INVOICE
Invoice Number: INV-2024-001
Invoice Date: 2024-03-15
Bill To: Globex Corporation
Widget A    2 x 50.00    100.00
Subtotal: 100.00
Tax (10%): 10.00
Total: 110.00 USD"""
