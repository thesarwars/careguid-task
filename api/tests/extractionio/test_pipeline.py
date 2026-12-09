import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from documentsio.models import Document
from extractionio.django_rest.helpers import llm_client
from extractionio.models import Invoice
from tests.conftest import INVOICE_TEXT, make_pdf
from tests.extractionio.fakes import FakeClient, fake_message, invoice_json

URL = "/api/v1/documents/"


@pytest.fixture
def claude(monkeypatch, settings):
    settings.ANTHROPIC_API_KEY = "test-key"

    def install(*messages):
        client = FakeClient(messages)
        monkeypatch.setattr(llm_client, "get_client", lambda: client)
        return client
    return install


def upload(api, capture, name="inv.pdf", pages=None):
    with capture(execute=True):
        res = api.post(URL, {"files": [SimpleUploadedFile(name, make_pdf(pages or [INVOICE_TEXT]))]},
                       format="multipart")
    return Document.objects.get(pk=res.json()["accepted"][0]["id"])


@pytest.mark.django_db
def test_llm_extraction_clean_invoice(api, claude, django_capture_on_commit_callbacks):
    client = claude(fake_message({"invoices": [invoice_json()]}))
    doc = upload(api, django_capture_on_commit_callbacks)

    assert doc.status == "completed", list(doc.events.values_list("message", flat=True))
    inv = doc.invoices.get()
    assert (inv.invoice_number, str(inv.total), inv.currency, inv.method) == ("INV-2024-001", "110.0000", "USD", "llm")
    assert inv.line_items.count() == 1 and inv.prompt_version
    assert inv.review_status == "auto_approved"
    assert doc.events.filter(stage="extraction", details__llm_calls=1).exists()
    assert doc.processing_ms is not None and doc.progress == 100
    assert len(client.calls) == 1


@pytest.mark.django_db
def test_llm_inconsistent_totals_flagged(api, claude, django_capture_on_commit_callbacks):
    claude(fake_message({"invoices": [invoice_json(total=150.0)]}))
    doc = upload(api, django_capture_on_commit_callbacks)
    assert doc.status == "needs_review"
    assert doc.validation_issues.filter(rule="total_mismatch").exists()


@pytest.mark.django_db
def test_multi_invoice_pdf_windows(api, claude, settings, django_capture_on_commit_callbacks):
    settings.LLM_WINDOW_MAX_PAGES = 2
    client = claude(
        fake_message({"invoices": [invoice_json(invoice_number="A", page_start=1, page_end=2)]}),
        fake_message({"invoices": [invoice_json(invoice_number="B", page_start=3, page_end=3)]}),
    )
    doc = upload(api, django_capture_on_commit_callbacks, pages=[INVOICE_TEXT] * 3)
    assert len(client.calls) == 2
    assert list(doc.invoices.values_list("invoice_number", "page_start")) == [("A", 1), ("B", 3)]


@pytest.mark.django_db
def test_refusal_fails_document_without_retry(api, claude, django_capture_on_commit_callbacks):
    claude(fake_message({"invoices": []}, stop_reason="refusal"))
    doc = upload(api, django_capture_on_commit_callbacks)
    assert doc.status == "failed" and "declined" in doc.error_message


@pytest.mark.django_db
def test_rules_fallback_without_llm(api, settings, django_capture_on_commit_callbacks):
    settings.ANTHROPIC_API_KEY = ""
    doc = upload(api, django_capture_on_commit_callbacks)
    inv = doc.invoices.get()
    assert inv.method == "rules"
    assert (inv.invoice_number, str(inv.total), str(inv.tax), inv.customer_name) == (
        "INV-2024-001", "110.0000", "10.0000", "Globex Corporation")
    assert doc.status == "needs_review"  # rule-based confidence always routes to review


@pytest.mark.django_db
def test_csv_register_uses_column_mapping(api, claude, django_capture_on_commit_callbacks):
    client = claude(fake_message({"invoices": []}))
    csv = b"Invoice No,Supplier,Customer,Date,Subtotal,Tax,Total,Currency\nR-1,Acme,Globex,2024-02-01,100,10,110,USD\n"
    with django_capture_on_commit_callbacks(execute=True):
        res = api.post(URL, {"files": [SimpleUploadedFile("r.csv", csv)]}, format="multipart")
    doc = Document.objects.get(pk=res.json()["accepted"][0]["id"])
    assert doc.invoices.get().method == "column_mapping"
    assert client.calls == []  # no LLM call for a mappable register
    assert doc.status == "completed"
    assert Invoice.objects.filter(search_vector__isnull=False).count() == 1
