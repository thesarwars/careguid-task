import datetime as dt
from decimal import Decimal

import pytest

from documentsio.models import Document
from extractionio.choices import ReviewStatus
from extractionio.models import Invoice, LineItem
from validationio.choices import RuleCode
from validationio.django_rest.helpers.runner import validate_document

GOOD_CONF = {k: 0.95 for k in ("invoice_number", "invoice_date", "supplier_name", "customer_name",
                                "subtotal", "tax", "total", "currency")}


def make_doc(user, name="a.pdf", sha="x" * 64, **kw):
    return Document.objects.create(owner=user, batch_id="00000000-0000-0000-0000-000000000000",
                                   original_name=name, file="documents/x.pdf", file_type="pdf",
                                   mime_type="application/pdf", size_bytes=1, sha256=sha, **kw)


def make_invoice(doc, items=(("Widget", 2, 50, 100),), **fields):
    values = dict(invoice_number="INV-1", invoice_date=dt.date(2024, 3, 15), supplier_name="Acme",
                  customer_name="Globex", subtotal=Decimal("100"), tax=Decimal("10"), total=Decimal("110"),
                  currency="USD", field_confidence=GOOD_CONF)
    values.update(fields)
    inv = Invoice.objects.create(document=doc, **values)
    for pos, (desc, qty, price, amount) in enumerate(items, start=1):
        LineItem.objects.create(invoice=inv, position=pos, description=desc,
                                quantity=None if qty is None else Decimal(str(qty)),
                                unit_price=None if price is None else Decimal(str(price)),
                                amount=None if amount is None else Decimal(str(amount)))
    return inv


def rules(doc):
    return sorted(doc.validation_issues.values_list("rule", flat=True))


@pytest.mark.django_db
def test_clean_invoice_is_auto_approved(user):
    doc = make_doc(user)
    inv = make_invoice(doc)
    assert validate_document(doc) == "completed"
    assert rules(doc) == []
    inv.refresh_from_db()
    assert inv.review_status == ReviewStatus.AUTO_APPROVED


@pytest.mark.django_db
def test_missing_fields(user):
    doc = make_doc(user)
    make_invoice(doc, invoice_number=None, supplier_name=None, currency=None, tax=None, subtotal=None)
    assert validate_document(doc) == "needs_review"
    issues = {(i.rule, i.field, i.severity) for i in doc.validation_issues.all()}
    assert ("missing_field", "invoice_number", "error") in issues
    assert ("missing_field", "supplier_name", "error") in issues
    assert ("missing_field", "currency", "warning") in issues
    assert ("missing_field", "tax", "info") in issues


@pytest.mark.django_db
def test_total_mismatch(user):
    doc = make_doc(user)
    make_invoice(doc, total=Decimal("120"))
    validate_document(doc)
    issue = doc.validation_issues.get(rule=RuleCode.TOTAL_MISMATCH)
    assert issue.details["difference"] == "10.0000"


@pytest.mark.django_db
def test_rounding_within_tolerance_passes(user):
    doc = make_doc(user)
    make_invoice(doc, subtotal=Decimal("100"), tax=Decimal("10.005"), total=Decimal("110.01"),
                 items=(("W", 2, 50, 100),))
    validate_document(doc)
    assert RuleCode.TOTAL_MISMATCH not in rules(doc)


@pytest.mark.django_db
def test_line_items_mismatch_and_line_math(user):
    doc = make_doc(user)
    make_invoice(doc, items=(("A", 2, 50, 90), ("B", None, None, 5)))
    validate_document(doc)
    assert RuleCode.LINE_ITEMS_MISMATCH in rules(doc)
    assert RuleCode.LINE_ITEM_MATH in rules(doc)


@pytest.mark.django_db
def test_line_items_compared_to_total_when_no_subtotal_or_tax(user):
    doc = make_doc(user)
    make_invoice(doc, subtotal=None, tax=None, total=Decimal("50"), items=(("A", 1, 40, 40),))
    validate_document(doc)
    assert RuleCode.LINE_ITEMS_MISMATCH in rules(doc)


@pytest.mark.django_db
def test_invalid_numbers_and_dates(user):
    doc = make_doc(user)
    make_invoice(doc, tax=Decimal("500"), subtotal=Decimal("-10"), total=Decimal("110"),
                 invoice_date=dt.date(1990, 1, 1), items=())
    validate_document(doc)
    found = rules(doc)
    assert RuleCode.INVALID_NUMBER in found and RuleCode.NEGATIVE_AMOUNT in found
    assert RuleCode.INVALID_DATE in found


@pytest.mark.django_db
def test_unparseable_raw_value_reported_as_invalid(user):
    doc = make_doc(user)
    make_invoice(doc, total=None, raw_output={"total": "1O0.OO"}, items=())
    validate_document(doc)
    assert doc.validation_issues.get(field="total").rule == RuleCode.INVALID_NUMBER


@pytest.mark.django_db
def test_credit_note_negative_amounts_allowed(user):
    doc = make_doc(user)
    make_invoice(doc, subtotal=Decimal("-100"), tax=Decimal("-10"), total=Decimal("-110"),
                 items=(("Refund", 1, -100, -100),))
    validate_document(doc)
    assert RuleCode.NEGATIVE_AMOUNT not in rules(doc)


@pytest.mark.django_db
def test_duplicate_invoice_across_documents(user, other_user):
    first = make_doc(user, "jan.pdf", sha="a" * 64)
    make_invoice(first, supplier_name="ACME ")
    second = make_doc(user, "jan-copy.pdf", sha="b" * 64)
    make_invoice(second)
    other = make_doc(other_user, "theirs.pdf", sha="c" * 64)
    make_invoice(other)  # another user's invoice must never match

    validate_document(second)
    issue = second.validation_issues.get(rule=RuleCode.DUPLICATE_INVOICE)
    assert [m["document_name"] for m in issue.details["matches"]] == ["jan.pdf"]
    validate_document(other)
    assert RuleCode.DUPLICATE_INVOICE not in rules(other)


@pytest.mark.django_db
def test_duplicate_file_and_no_invoice(user):
    original = make_doc(user, "orig.pdf")
    copy = make_doc(user, "copy.pdf", duplicate_of=original)
    assert validate_document(copy) == "needs_review"
    assert rules(copy) == [RuleCode.DUPLICATE_FILE, RuleCode.NO_INVOICE_FOUND]


@pytest.mark.django_db
def test_low_confidence(user):
    doc = make_doc(user)
    make_invoice(doc, field_confidence={**GOOD_CONF, "total": 0.3})
    validate_document(doc)
    assert doc.validation_issues.get(rule=RuleCode.LOW_CONFIDENCE).field == "total"


@pytest.mark.django_db
def test_revalidation_replaces_open_issues_and_keeps_approval(user):
    doc = make_doc(user)
    inv = make_invoice(doc, total=Decimal("999"))
    validate_document(doc)
    Invoice.objects.filter(pk=inv.pk).update(total=Decimal("110"))
    assert validate_document(doc) == "completed"
    assert rules(doc) == []
