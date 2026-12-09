"""Generate the labeled evaluation dataset: synthetic invoices + ground-truth JSON.

Every file is rendered from a ground-truth record, so labels are exact by construction.
Covers digital PDFs (3 layouts), multi-invoice PDFs, a multi-page invoice, scanned/noisy
PDFs and images (PNG/JPG/multi-frame TIFF), XLSX (multi-sheet), XLS, CSV, invoices with
deliberate arithmetic errors / missing fields, a duplicate upload and corrupted files.

    api/.venv/bin/python eval/generate.py            # writes eval/dataset/
"""

from __future__ import annotations

import io
import json
import random
import shutil
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
from faker import Faker
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent / "dataset"
FILES = OUT / "files"
SEED = 1309
rng = random.Random(SEED)
fake = Faker()
Faker.seed(SEED)

CURRENCIES = {"USD": "$", "EUR": "€", "GBP": "£"}
PRODUCTS = [
    "Cloud hosting (monthly)",
    "Managed database instance",
    "Consulting hours",
    "Laptop stand",
    "Office chairs",
    "Printer toner cartridge",
    "Software licence - annual",
    "Security audit",
    "Network switch 24-port",
    "Technical support plan",
    "Shipping & handling",
    "USB-C docking station",
    "Copy paper A4 (box)",
    "Data migration service",
    "Training workshop",
    "SSL certificate",
]
D2 = Decimal("0.01")


def money(x) -> Decimal:
    return Decimal(str(x)).quantize(D2, rounding=ROUND_HALF_UP)


@dataclass
class Line:
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


@dataclass
class Invoice:
    invoice_number: str | None
    invoice_date: str | None  # ISO
    supplier_name: str | None
    customer_name: str | None
    subtotal: Decimal | None
    tax: Decimal | None
    total: Decimal | None
    currency: str | None
    line_items: list[Line] = field(default_factory=list)


@dataclass
class Case:
    file: str
    category: str
    expect: str  # "processed" | "rejected_or_failed"
    invoices: list[Invoice] = field(default_factory=list)
    expect_review: bool = False  # validation should flag it for manual review
    expect_rules: list[str] = field(default_factory=list)
    expect_duplicate: bool = False
    notes: str = ""


def make_invoice(
    n_lines: int | None = None, currency: str | None = None, tax_rate: Decimal | None = None
) -> Invoice:
    currency = currency or rng.choice(list(CURRENCIES))
    lines = []
    for _ in range(n_lines or rng.randint(1, 6)):
        qty = Decimal(rng.choice([1, 1, 2, 3, 4, 5, 10, 12]))
        price = money(rng.uniform(8, 900))
        lines.append(Line(rng.choice(PRODUCTS), qty, price, money(qty * price)))
    subtotal = money(sum(li.amount for li in lines))
    rate = tax_rate if tax_rate is not None else Decimal(rng.choice(["0.05", "0.075", "0.10", "0.20"]))
    tax = money(subtotal * rate)
    d = date(2024, 1, 1) + timedelta(days=rng.randint(0, 700))
    return Invoice(
        invoice_number=f"{rng.choice(['INV', 'IN', 'BILL', 'SI'])}-{d.year}-{rng.randint(1000, 99999)}",
        invoice_date=d.isoformat(),
        supplier_name=fake.company(),
        customer_name=fake.company(),
        subtotal=subtotal,
        tax=tax,
        total=money(subtotal + tax),
        currency=currency,
        line_items=lines,
    )


def fmt_date(iso: str, style: int) -> str:
    d = date.fromisoformat(iso)
    return [d.isoformat(), d.strftime("%d %B %Y"), d.strftime("%B %d, %Y"), d.strftime("%d-%b-%Y")][style % 4]


def fmt_money(v: Decimal, cur: str, symbol: bool) -> str:
    return f"{CURRENCIES[cur]}{v:,.2f}" if symbol else f"{v:,.2f} {cur}"


# --------------------------------------------------------------------------- text layouts


def invoice_lines(inv: Invoice, layout: int) -> list[str]:
    """Plain-text rendering used for PDFs and images. Three distinct layouts."""
    sym = layout != 1
    m = lambda v: fmt_money(v, inv.currency, sym) if v is not None else ""  # noqa: E731
    head: list[str]
    if layout == 0:
        head = [inv.supplier_name or "", fake.street_address(), "", "INVOICE", ""]
        if inv.invoice_number:
            head.append(f"Invoice Number: {inv.invoice_number}")
        if inv.invoice_date:
            head.append(f"Invoice Date: {fmt_date(inv.invoice_date, 0)}")
        head += [f"Bill To: {inv.customer_name}", f"Currency: {inv.currency}", ""]
        head.append(f"{'Description':<34}{'Qty':>5}{'Unit Price':>14}{'Amount':>14}")
    elif layout == 1:
        head = ["TAX INVOICE", f"From: {inv.supplier_name}", f"To: {inv.customer_name}", ""]
        if inv.invoice_number:
            head.append(f"Invoice No. {inv.invoice_number}")
        if inv.invoice_date:
            head.append(f"Date: {fmt_date(inv.invoice_date, 1)}")
        head += ["", f"{'Item':<34}{'Qty':>5}{'Rate':>14}{'Line Total':>14}"]
    else:
        head = [f"{inv.supplier_name}  |  Invoice {inv.invoice_number or ''}".rstrip(), ""]
        if inv.invoice_date:
            head.append(f"Issued {fmt_date(inv.invoice_date, 2)}")
        head += [
            f"Customer: {inv.customer_name}",
            "",
            f"{'Service':<34}{'Units':>5}{'Price':>14}{'Total':>14}",
        ]
    body = [
        f"{li.description[:33]:<34}{li.quantity:>5}{m(li.unit_price):>14}{m(li.amount):>14}"
        for li in inv.line_items
    ]
    tax_label = {0: "Tax", 1: "VAT", 2: "Sales tax"}[layout]
    total_label = {0: "Total", 1: "Amount Due", 2: "Grand Total"}[layout]
    foot = [
        "",
        f"{'Subtotal:':>53}{m(inv.subtotal):>14}",
        f"{tax_label + ':':>53}{m(inv.tax):>14}",
        f"{total_label + ':':>53}{m(inv.total):>14}",
        "",
        "Payment terms: 30 days. Thank you for your business.",
    ]
    return head + body + foot


def draw_page(c: canvas.Canvas, lines: list[str]) -> None:
    y = 800
    c.setFont("Courier", 9)
    for line in lines:
        c.drawString(40, y, line)
        y -= 13


def pdf_from_pages(pages: list[list[str]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for lines in pages:
        draw_page(c, lines)
        c.showPage()
    c.save()
    return buf.getvalue()


def _font(size: int):
    for name in (
        "Courier New.ttf",
        "DejaVuSansMono.ttf",
        "/System/Library/Fonts/Supplemental/Courier New.ttf",
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def scan_image(lines: list[str], quality: str) -> Image.Image:
    """Render text like a photocopy/phone scan: grey paper, noise, blur, slight skew."""
    img = Image.new("L", (1700, 2200), 245)
    draw = ImageDraw.Draw(img)
    font = _font(26)
    y = 120
    for line in lines:
        draw.text((90, y), line, fill=25, font=font)
        y += 38
    angle = {"good": 0.6, "fair": 1.5, "poor": 2.8}[quality] * rng.choice([-1, 1])
    img = img.rotate(angle, expand=True, fillcolor=235)
    noise_amount = {"good": 6, "fair": 14, "poor": 26}[quality]
    noise = Image.effect_noise(img.size, noise_amount).convert("L")
    img = Image.blend(img, noise, 0.12 if quality != "poor" else 0.2)
    img = img.filter(ImageFilter.GaussianBlur({"good": 0.4, "fair": 0.9, "poor": 1.4}[quality]))
    if quality == "poor":
        img = img.resize((img.width // 2, img.height // 2)).resize(img.size)  # low resolution capture
    return img


def image_bytes(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def scanned_pdf(images: list[Image.Image]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    for img in images:
        c.drawImage(ImageReader(img.convert("RGB")), 0, 0, width=w, height=h)
        c.showPage()
    c.save()
    return buf.getvalue()


# --------------------------------------------------------------------------- spreadsheets


def register_rows(invoices: list[Invoice], with_lines: bool) -> pd.DataFrame:
    rows = []
    for inv in invoices:
        base = {
            "Invoice No": inv.invoice_number,
            "Invoice Date": inv.invoice_date,
            "Vendor": inv.supplier_name,
            "Customer": inv.customer_name,
            "Currency": inv.currency,
        }
        if with_lines:
            for li in inv.line_items:
                rows.append(
                    {
                        **base,
                        "Description": li.description,
                        "Qty": float(li.quantity),
                        "Unit Price": float(li.unit_price),
                        "Line Total": float(li.amount),
                        "Subtotal": float(inv.subtotal),
                        "Tax": float(inv.tax),
                        "Total": float(inv.total),
                    }
                )
        else:
            rows.append(
                {**base, "Subtotal": float(inv.subtotal), "Tax": float(inv.tax), "Total": float(inv.total)}
            )
    return pd.DataFrame(rows)


def strip_lines(inv: Invoice) -> Invoice:
    """Summary registers carry no line items, so the ground truth has none either."""
    return Invoice(
        inv.invoice_number,
        inv.invoice_date,
        inv.supplier_name,
        inv.customer_name,
        inv.subtotal,
        inv.tax,
        inv.total,
        inv.currency,
        [],
    )


# --------------------------------------------------------------------------- build


def build() -> list[Case]:
    if OUT.exists():
        shutil.rmtree(OUT)
    FILES.mkdir(parents=True)
    cases: list[Case] = []

    def write(name: str, data: bytes) -> str:
        (FILES / name).write_bytes(data)
        return name

    # 1. Digital PDFs, three layouts
    for i in range(9):
        inv = make_invoice()
        cases.append(
            Case(
                write(f"digital_{i + 1:02d}.pdf", pdf_from_pages([invoice_lines(inv, i % 3)])),
                "digital_pdf",
                "processed",
                [inv],
            )
        )

    # 2. Several invoices in one PDF (one per page)
    for i in range(2):
        invs = [make_invoice() for _ in range(3)]
        data = pdf_from_pages([invoice_lines(inv, (i + k) % 3) for k, inv in enumerate(invs)])
        cases.append(Case(write(f"multi_invoice_{i + 1}.pdf", data), "multi_invoice_pdf", "processed", invs))

    # 3. One long invoice spanning two pages
    inv = make_invoice(n_lines=60)
    lines = invoice_lines(inv, 0)
    split = 50
    cases.append(
        Case(
            write("multipage_invoice.pdf", pdf_from_pages([lines[:split], ["(continued)"] + lines[split:]])),
            "multipage_pdf",
            "processed",
            [inv],
            notes="60 line items across 2 pages",
        )
    )

    # 4. Scanned PDFs (image only, no text layer) at three quality levels
    for i, quality in enumerate(["good", "fair", "poor"]):
        inv = make_invoice(n_lines=rng.randint(2, 4))
        data = scanned_pdf([scan_image(invoice_lines(inv, i % 3), quality)])
        cases.append(
            Case(
                write(f"scanned_{quality}.pdf", data),
                "scanned_pdf",
                "processed",
                [inv],
                notes=f"{quality} scan",
            )
        )

    # 5. Images: PNG, low-quality JPEG, multi-frame TIFF
    for i, quality in enumerate(["good", "fair"]):
        inv = make_invoice(n_lines=3)
        cases.append(
            Case(
                write(f"photo_{quality}.png", image_bytes(scan_image(invoice_lines(inv, i), quality), "PNG")),
                "image",
                "processed",
                [inv],
            )
        )
    for i, quality in enumerate(["good", "poor"]):
        inv = make_invoice(n_lines=2)
        jpg = image_bytes(
            scan_image(invoice_lines(inv, 2 - i), quality).convert("RGB"),
            "JPEG",
            quality=55 if quality == "poor" else 85,
        )
        cases.append(Case(write(f"receipt_{quality}.jpg", jpg), "image", "processed", [inv]))
    invs = [make_invoice(n_lines=2) for _ in range(2)]
    frames = [scan_image(invoice_lines(inv, k), "good") for k, inv in enumerate(invs)]
    buf = io.BytesIO()
    frames[0].save(buf, format="TIFF", save_all=True, append_images=frames[1:], compression="tiff_lzw")
    cases.append(
        Case(write("fax_batch.tiff", buf.getvalue()), "image", "processed", invs, notes="2-page TIFF")
    )

    # 6. Spreadsheets: XLSX with two sheets (line-level + summary register), XLS, CSVs
    sheet_a = [make_invoice(n_lines=rng.randint(1, 4)) for _ in range(4)]
    sheet_b = [make_invoice() for _ in range(5)]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame([["Accounts payable export"], ["Generated by ERP"]]).to_excel(
            xw, sheet_name="Lines", index=False, header=False
        )
        register_rows(sheet_a, True).to_excel(xw, sheet_name="Lines", index=False, startrow=3)
        register_rows(sheet_b, False).to_excel(xw, sheet_name="Summary", index=False)
    cases.append(
        Case(
            write("ap_export.xlsx", buf.getvalue()),
            "spreadsheet",
            "processed",
            sheet_a + [strip_lines(i) for i in sheet_b],
            notes="2 sheets, title rows above header",
        )
    )

    xls_invs = [make_invoice() for _ in range(4)]
    import xlwt  # only needed to write the legacy format

    wb = xlwt.Workbook()
    ws = wb.add_sheet("Invoices")
    frame = register_rows(xls_invs, False)
    for c, col in enumerate(frame.columns):
        ws.write(0, c, col)
    for r, row in enumerate(frame.itertuples(index=False), start=1):
        for c, v in enumerate(row):
            ws.write(r, c, v)
    buf = io.BytesIO()
    wb.save(buf)
    cases.append(
        Case(
            write("legacy_register.xls", buf.getvalue()),
            "spreadsheet",
            "processed",
            [strip_lines(i) for i in xls_invs],
        )
    )

    csv_invs = [make_invoice(n_lines=rng.randint(1, 3)) for _ in range(3)]
    cases.append(
        Case(
            write("vendor_lines.csv", register_rows(csv_invs, True).to_csv(index=False).encode()),
            "csv",
            "processed",
            csv_invs,
        )
    )
    csv2 = [make_invoice() for _ in range(4)]
    cases.append(
        Case(
            write(
                "register_semicolon.csv",
                register_rows(csv2, False).to_csv(index=False, sep=";").encode("utf-8-sig"),
            ),
            "csv",
            "processed",
            [strip_lines(i) for i in csv2],
            notes="semicolon delimiter, UTF-8 BOM",
        )
    )

    # 7. Validation cases: wrong totals, missing fields
    inv = make_invoice()
    inv.total = money(inv.total + Decimal("50.00"))
    cases.append(
        Case(
            write("bad_total.pdf", pdf_from_pages([invoice_lines(inv, 0)])),
            "validation",
            "processed",
            [inv],
            expect_review=True,
            expect_rules=["total_mismatch"],
            notes="total is 50.00 too high",
        )
    )
    inv = make_invoice(n_lines=3)
    inv.line_items[0].amount = money(inv.line_items[0].amount + Decimal("10"))
    cases.append(
        Case(
            write("bad_line_math.pdf", pdf_from_pages([invoice_lines(inv, 1)])),
            "validation",
            "processed",
            [inv],
            expect_review=True,
            expect_rules=["line_item_math"],
            notes="first line amount != qty x price",
        )
    )
    inv = make_invoice()
    inv.invoice_date = None
    inv.invoice_number = None
    cases.append(
        Case(
            write("missing_fields.pdf", pdf_from_pages([invoice_lines(inv, 0)])),
            "validation",
            "processed",
            [inv],
            expect_review=True,
            expect_rules=["missing_field"],
            notes="no invoice number or date printed",
        )
    )

    # 8. Exact duplicate upload of the first digital PDF
    dup = cases[0]
    cases.append(
        Case(
            write("digital_01_copy.pdf", (FILES / dup.file).read_bytes()),
            "duplicate",
            "processed",
            dup.invoices,
            expect_review=True,
            expect_duplicate=True,
            expect_rules=["duplicate_file"],
        )
    )

    # 9. Corrupted / unusable files
    good_pdf = (FILES / "digital_02.pdf").read_bytes()
    cases.append(
        Case(
            write("truncated.pdf", good_pdf[: len(good_pdf) // 3]),
            "corrupted",
            "rejected_or_failed",
            notes="cut mid-stream",
        )
    )
    cases.append(
        Case(
            write("random_bytes.pdf", bytes(rng.getrandbits(8) for _ in range(4096))),
            "corrupted",
            "rejected_or_failed",
        )
    )
    cases.append(Case(write("empty.csv", b""), "corrupted", "rejected_or_failed"))
    xlsx = (FILES / "ap_export.xlsx").read_bytes()
    cases.append(
        Case(
            write("broken.xlsx", xlsx[: len(xlsx) // 2]),
            "corrupted",
            "rejected_or_failed",
            notes="truncated zip",
        )
    )
    cases.append(
        Case(
            write("blank_page.pdf", pdf_from_pages([[""]])),
            "corrupted",
            "rejected_or_failed",
            notes="no content",
        )
    )
    return cases


def to_json(obj):
    if isinstance(obj, Decimal):
        return f"{obj:.2f}"
    raise TypeError(type(obj))


def main() -> None:
    cases = build()
    labels = {"seed": SEED, "cases": [asdict(c) for c in cases]}
    (OUT / "labels.json").write_text(json.dumps(labels, indent=2, default=to_json, ensure_ascii=False))
    n_inv = sum(len(c.invoices) for c in cases)
    print(f"wrote {len(cases)} files with {n_inv} ground-truth invoices to {OUT}")


if __name__ == "__main__":
    main()
