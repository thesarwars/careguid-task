import datetime as dt
from decimal import Decimal

import pytest

from tests.validationio.test_rules import make_doc, make_invoice

URL = "/api/v1/cross-verifications/"


@pytest.fixture
def pair(user):
    pdf = make_doc(user, "invoices.pdf", sha="1" * 64, status="completed")
    sheet = make_doc(user, "ledger.xlsx", sha="2" * 64, status="completed", )
    make_invoice(pdf, invoice_number="INV-1", supplier_name="Acme Ltd")
    make_invoice(pdf, invoice_number="INV-2", total=Decimal("200"))
    make_invoice(pdf, invoice_number="INV-3")
    make_invoice(sheet, invoice_number="inv 1", supplier_name="ACME LIMITED", items=())  # same invoice
    make_invoice(sheet, invoice_number="INV-2", total=Decimal("210"), invoice_date=dt.date(2024, 3, 16))
    make_invoice(sheet, invoice_number="INV-9")
    return pdf, sheet


def run(api, capture, source, target, **extra):
    with capture(execute=True):
        res = api.post(URL, {"source_document": str(source.pk), "target_document": str(target.pk), **extra},
                       format="json")
    assert res.status_code == 201, res.json()
    return api.get(f"{URL}{res.json()['id']}/").json()


@pytest.mark.django_db
def test_pdf_vs_excel(api, pair, django_capture_on_commit_callbacks):
    result = run(api, django_capture_on_commit_callbacks, *pair)
    assert result["status"] == "mismatched"
    assert result["summary"]["matched"] == 1 and result["summary"]["mismatched"] == 1
    assert result["summary"]["only_in_source"] == 1 and result["summary"]["only_in_target"] == 1
    inv2 = next(i for i in result["items"] if i["invoice_number"] == "INV-2")
    assert {d["field"] for d in inv2["differences"]} == {"total", "invoice_date"}


@pytest.mark.django_db
def test_tolerance(api, pair, django_capture_on_commit_callbacks):
    result = run(api, django_capture_on_commit_callbacks, *pair, tolerance="15")
    inv2 = next(i for i in result["items"] if i["invoice_number"] == "INV-2")
    assert {d["field"] for d in inv2["differences"]} == {"invoice_date"}


@pytest.mark.django_db
def test_rejects_same_or_foreign_or_unfinished(api, user, other_user, pair):
    pdf, sheet = pair
    assert api.post(URL, {"source_document": str(pdf.pk), "target_document": str(pdf.pk)},
                    format="json").status_code == 400
    theirs = make_doc(other_user, "x.pdf", sha="3" * 64, status="completed")
    assert api.post(URL, {"source_document": str(pdf.pk), "target_document": str(theirs.pk)},
                    format="json").status_code == 400
    pending = make_doc(user, "p.pdf", sha="4" * 64, status="parsing")
    assert api.post(URL, {"source_document": str(pdf.pk), "target_document": str(pending.pk)},
                    format="json").status_code == 400
