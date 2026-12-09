import pandas as pd
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from documentsio.choices import DocumentStatus, FileType
from documentsio.models import Document
from tests.conftest import INVOICE_TEXT, make_pdf, make_xlsx

URL = "/api/v1/documents/"


def upload(api, files, capture):
    with capture(execute=True):
        return api.post(URL, {"files": files}, format="multipart")


def pdf_file(name="inv.pdf", pages=None):
    return SimpleUploadedFile(name, make_pdf(pages or [INVOICE_TEXT]), content_type="application/pdf")


@pytest.mark.django_db
def test_requires_authentication(client):
    assert client.get(URL).status_code == 401


@pytest.mark.django_db
def test_upload_multiple_files_processes_in_background(api, django_capture_on_commit_callbacks):
    xlsx = SimpleUploadedFile("reg.xlsx", make_xlsx({"S": pd.DataFrame({"Invoice": ["A"], "Total": [1]})}))
    csv = SimpleUploadedFile("reg.csv", b"Invoice,Total\nA,1\n")
    res = upload(api, [pdf_file(), xlsx, csv], django_capture_on_commit_callbacks)

    assert res.status_code == 201, res.json()
    body = res.json()
    assert len(body["accepted"]) == 3 and body["rejected"] == []
    docs = Document.objects.all()
    assert {d.file_type for d in docs} == {FileType.PDF, FileType.SPREADSHEET, FileType.CSV}
    for doc in docs:
        assert doc.status == DocumentStatus.COMPLETED, doc.error_message
        assert doc.pages.count() >= 1
        assert doc.events.filter(stage="parsing").exists()
        # stored under a generated name, never the client filename
        assert doc.original_name not in doc.file.name


@pytest.mark.django_db
def test_partial_rejection(api, django_capture_on_commit_callbacks):
    bad = SimpleUploadedFile("evil.exe", b"MZ\x90")
    fake = SimpleUploadedFile("fake.pdf", b"not a pdf")
    res = upload(api, [pdf_file(), bad, fake], django_capture_on_commit_callbacks)
    assert res.status_code == 201
    assert len(res.json()["accepted"]) == 1
    assert {r["filename"] for r in res.json()["rejected"]} == {"evil.exe", "fake.pdf"}


@pytest.mark.django_db
def test_all_rejected_returns_400(api, django_capture_on_commit_callbacks):
    res = upload(api, [SimpleUploadedFile("a.txt", b"hello")], django_capture_on_commit_callbacks)
    assert res.status_code == 400
    assert Document.objects.count() == 0


@pytest.mark.django_db
def test_large_pdf_is_chunked(api, django_capture_on_commit_callbacks):
    pages = [f"Page {i} of the big report " * 4 for i in range(1, 61)]
    res = upload(api, [pdf_file("big.pdf", pages)], django_capture_on_commit_callbacks)
    doc = Document.objects.get(pk=res.json()["accepted"][0]["id"])
    assert doc.status == DocumentStatus.COMPLETED
    assert doc.page_count == 60
    assert list(doc.pages.values_list("page_number", flat=True)) == list(range(1, 61))
    assert doc.events.filter(message__startswith="Split 60 pages").exists()


@pytest.mark.django_db
def test_corrupted_file_marked_failed_and_reprocessable(api, django_capture_on_commit_callbacks):
    res = upload(api, [pdf_file()], django_capture_on_commit_callbacks)
    doc = Document.objects.get(pk=res.json()["accepted"][0]["id"])
    # Damage the stored file after upload to simulate a broken PDF body.
    with open(doc.file.path, "wb") as fh:
        fh.write(b"%PDF-1.4 truncated")
    with django_capture_on_commit_callbacks(execute=True):
        assert api.post(f"{URL}{doc.pk}/reprocess/").status_code == 202
    doc.refresh_from_db()
    assert doc.status == DocumentStatus.FAILED
    assert "damaged" in doc.error_message
    assert doc.attempts == 2

    # restore and bulk-reprocess failed jobs
    with open(doc.file.path, "wb") as fh:
        fh.write(make_pdf([INVOICE_TEXT]))
    with django_capture_on_commit_callbacks(execute=True):
        res = api.post(f"{URL}reprocess-failed/")
    assert res.json()["queued"] == 1
    doc.refresh_from_db()
    assert doc.status == DocumentStatus.COMPLETED


@pytest.mark.django_db
def test_duplicate_file_is_linked(api, django_capture_on_commit_callbacks):
    data = make_pdf([INVOICE_TEXT])  # identical bytes under two names
    upload(api, [SimpleUploadedFile("a.pdf", data)], django_capture_on_commit_callbacks)
    upload(api, [SimpleUploadedFile("b.pdf", data)], django_capture_on_commit_callbacks)
    first, second = Document.objects.order_by("created_at")
    assert second.duplicate_of_id == first.pk


@pytest.mark.django_db
def test_status_pages_and_owner_isolation(api, other_user, django_capture_on_commit_callbacks):
    res = upload(api, [pdf_file()], django_capture_on_commit_callbacks)
    doc_id = res.json()["accepted"][0]["id"]

    status = api.get(f"{URL}{doc_id}/status/").json()
    assert status["status"] == "completed" and status["progress"] == 100
    bulk = api.get(f"{URL}status/", {"ids": doc_id}).json()
    assert bulk[0]["id"] == doc_id
    pages = api.get(f"{URL}{doc_id}/pages/").json()
    assert "INV-2024-001" in pages["results"][0]["text"]
    detail = api.get(f"{URL}{doc_id}/").json()
    assert detail["events"]

    api.force_authenticate(other_user)
    assert api.get(f"{URL}{doc_id}/").status_code == 404
    assert api.get(URL).json()["count"] == 0


@pytest.mark.django_db
def test_list_filters(api, django_capture_on_commit_callbacks):
    upload(api, [pdf_file("alpha.pdf"), SimpleUploadedFile("b.csv", b"a,b\n1,2\n")],
           django_capture_on_commit_callbacks)
    assert api.get(URL, {"file_type": "csv"}).json()["count"] == 1
    assert api.get(URL, {"name": "alpha"}).json()["count"] == 1
    assert api.get(URL, {"status": "failed"}).json()["count"] == 0


@pytest.mark.django_db
def test_reprocess_conflict_while_running(api, django_capture_on_commit_callbacks):
    res = upload(api, [pdf_file()], django_capture_on_commit_callbacks)
    doc_id = res.json()["accepted"][0]["id"]
    Document.objects.filter(pk=doc_id).update(status=DocumentStatus.PARSING)
    assert api.post(f"{URL}{doc_id}/reprocess/").status_code == 409
