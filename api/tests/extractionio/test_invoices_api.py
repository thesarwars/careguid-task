import datetime as dt
from decimal import Decimal

import pytest

from extractionio.models import Correction
from tests.validationio.test_rules import make_doc, make_invoice
from validationio.django_rest.helpers.runner import validate_document

URL = "/api/v1/invoices/"


@pytest.fixture
def flagged(user):
    doc = make_doc(user)
    inv = make_invoice(doc, total=Decimal("150"))
    doc.status = validate_document(doc)
    doc.save()
    return inv


@pytest.mark.django_db
def test_list_detail_and_filters(api, flagged):
    listing = api.get(URL).json()
    assert listing["count"] == 1 and listing["results"][0]["open_issue_count"] >= 1
    assert api.get(URL, {"review_status": "needs_review"}).json()["count"] == 1
    assert api.get(URL, {"supplier": "acm"}).json()["count"] == 1
    assert api.get(URL, {"total_min": 200}).json()["count"] == 0
    assert api.get(URL, {"has_issues": "true"}).json()["count"] == 1
    detail = api.get(f"{URL}{flagged.pk}/").json()
    assert detail["line_items"][0]["description"] == "Widget"
    assert any(i["rule"] == "total_mismatch" for i in detail["validation_issues"])


@pytest.mark.django_db
def test_correction_fixes_issue_and_records_audit(api, flagged):
    res = api.patch(f"{URL}{flagged.pk}/", {"fields": {"total": "110.00"}, "reason": "typo"}, format="json")
    assert res.status_code == 200, res.json()
    body = res.json()
    assert body["total"] == "110.0000" and body["is_corrected"] and body["review_status"] == "auto_approved"
    assert body["field_confidence"]["total"] == 1.0
    assert not [i for i in body["validation_issues"] if not i["is_resolved"]]
    c = Correction.objects.get()
    assert (c.field, c.old_value, c.new_value, c.reason) == ("total", "150.0000", "110.0000", "typo")
    flagged.document.refresh_from_db()
    assert flagged.document.status == "completed"
    assert flagged.document.events.filter(stage="correction").exists()


@pytest.mark.django_db
def test_correction_validation_errors(api, flagged):
    res = api.patch(f"{URL}{flagged.pk}/", {"fields": {"total": "abc", "invoice_date": "31/31/2024",
                                                       "currency": "ZZZ"}}, format="json")
    assert res.status_code == 400
    assert set(res.json()["errors"]) == {"total", "invoice_date", "currency"}
    assert api.patch(f"{URL}{flagged.pk}/", {"fields": {"embedding": "x"}}, format="json").status_code == 400
    assert api.patch(f"{URL}{flagged.pk}/", {}, format="json").status_code == 400


@pytest.mark.django_db
def test_line_item_correction(api, user):
    doc = make_doc(user)
    inv = make_invoice(doc, items=(("A", 2, 50, 90),))
    validate_document(doc)
    res = api.patch(f"{URL}{inv.pk}/", {"line_items": [
        {"description": "A", "quantity": "2", "unit_price": "50", "amount": "100"}]}, format="json")
    assert res.status_code == 200
    assert res.json()["line_items"][0]["amount"] == "100.0000"
    assert Correction.objects.get().field == "line_items"


@pytest.mark.django_db
def test_clear_field_with_null(api, flagged):
    res = api.patch(f"{URL}{flagged.pk}/", {"fields": {"customer_name": None}}, format="json")
    assert res.json()["customer_name"] is None


@pytest.mark.django_db
def test_approve_and_reject(api, flagged):
    res = api.post(f"{URL}{flagged.pk}/approve/", {"note": "checked with supplier"}, format="json")
    assert res.json()["review_status"] == "approved"
    assert all(i["is_resolved"] for i in res.json()["validation_issues"])
    flagged.document.refresh_from_db()
    assert flagged.document.status == "completed"
    assert api.post(f"{URL}{flagged.pk}/reject/").json()["review_status"] == "rejected"


@pytest.mark.django_db
def test_other_users_cannot_touch_invoice(api, other_user, flagged):
    api.force_authenticate(other_user)
    assert api.get(f"{URL}{flagged.pk}/").status_code == 404
    assert api.patch(f"{URL}{flagged.pk}/", {"fields": {"total": "1"}}, format="json").status_code == 404
    assert api.post(f"{URL}{flagged.pk}/approve/").status_code == 404


@pytest.mark.django_db
def test_issue_resolve_endpoint(api, user):
    doc = make_doc(user)
    make_invoice(doc, invoice_date=dt.date(1990, 1, 1))
    validate_document(doc)
    issues = api.get("/api/v1/issues/", {"is_resolved": "false"}).json()["results"]
    assert issues and issues[0]["document_name"] == "a.pdf"
    res = api.post(f"/api/v1/issues/{issues[0]['id']}/resolve/")
    assert res.json()["is_resolved"] and res.json()["resolved_by"] == "alice"
