import math

import pytest
from django.contrib.postgres.search import SearchVector

from documentsio.models import DocumentPage
from extractionio.django_rest.helpers.persist import INVOICE_SEARCH_VECTOR
from extractionio.models import Invoice
from searchio.django_rest.helpers import semantic
from searchio.django_rest.views import search as search_view
from tests.validationio.test_rules import make_doc, make_invoice

URL = "/api/v1/search/"
DIMS = 768


def unit(index: int) -> list[float]:
    v = [0.0] * DIMS
    v[index] = 1.0
    return v


@pytest.fixture
def corpus(user, other_user):
    d1 = make_doc(user, "acme.pdf", sha="a" * 64)
    d2 = make_doc(user, "cloud.pdf", sha="b" * 64)
    theirs = make_doc(other_user, "secret.pdf", sha="c" * 64)
    a = make_invoice(d1, invoice_number="INV-777", supplier_name="Acme Office Furniture",
                     items=(("Ergonomic chairs", 4, 25, 100),))
    b = make_invoice(d2, invoice_number="CL-42", supplier_name="Nimbus Cloud Hosting", currency="EUR",
                     items=(("Server hosting", 1, 100, 100),))
    make_invoice(theirs, invoice_number="INV-777", supplier_name="Acme Office Furniture")
    Invoice.objects.update(search_vector=INVOICE_SEARCH_VECTOR)
    DocumentPage.objects.create(document=d1, page_number=1, source="text_layer",
                                text="Delivery of ergonomic office chairs to the Dhaka branch")
    DocumentPage.objects.update(search_vector=SearchVector("text", config="english"))
    Invoice.objects.filter(pk=a.pk).update(embedding=unit(0))
    Invoice.objects.filter(pk=b.pk).update(embedding=unit(1))
    return a, b


@pytest.mark.django_db
def test_keyword_search_by_number_and_supplier(api, corpus):
    a, _ = corpus
    res = api.get(URL, {"q": "INV-777", "mode": "keyword"}).json()
    assert [i["id"] for i in res["invoices"]] == [a.pk]  # other user's copy excluded
    res = api.get(URL, {"q": "furniture", "mode": "keyword"}).json()
    assert res["invoices"][0]["supplier_name"] == "Acme Office Furniture"


@pytest.mark.django_db
def test_page_hits_have_highlighted_snippets(api, corpus):
    res = api.get(URL, {"q": "chairs Dhaka", "mode": "keyword"}).json()
    assert res["pages"][0]["document_name"] == "acme.pdf"
    assert "<mark>" in res["pages"][0]["snippet"]


@pytest.mark.django_db
def test_filters(api, corpus):
    assert api.get(URL, {"q": "hosting", "mode": "keyword", "currency": "USD"}).json()["invoices"] == []
    assert len(api.get(URL, {"q": "hosting", "mode": "keyword", "currency": "eur"}).json()["invoices"]) == 1


@pytest.mark.django_db
def test_semantic_falls_back_when_not_configured(api, corpus):
    res = api.get(URL, {"q": "cloud servers", "mode": "semantic"}).json()
    assert res["mode"] == "keyword" and res["semantic_available"] is False and res["notice"]


@pytest.mark.django_db
def test_semantic_and_hybrid(api, corpus, monkeypatch):
    _, b = corpus
    monkeypatch.setattr(search_view, "embeddings_available", lambda: True)
    # "cloud servers" lands closest to invoice b's vector
    query_vec = [0.0] * DIMS
    query_vec[0], query_vec[1] = 0.2, 0.98
    norm = math.sqrt(sum(x * x for x in query_vec))
    monkeypatch.setattr(semantic, "embed_query", lambda text: [x / norm for x in query_vec])

    res = api.get(URL, {"q": "cloud servers", "mode": "semantic"}).json()
    assert res["mode"] == "semantic" and res["invoices"][0]["id"] == b.pk
    assert res["invoices"][0]["score"] > 0.9
    assert len(res["invoices"]) == 1  # the unrelated invoice is below the similarity floor

    hybrid = api.get(URL, {"q": "hosting", "mode": "hybrid"}).json()
    assert hybrid["invoices"][0]["id"] == b.pk


@pytest.mark.django_db
def test_semantic_error_degrades(api, corpus, monkeypatch):
    monkeypatch.setattr(search_view, "embeddings_available", lambda: True)

    def boom(text):
        raise RuntimeError("embedding API down")
    monkeypatch.setattr(semantic, "embed_query", boom)
    res = api.get(URL, {"q": "furniture", "mode": "hybrid"}).json()
    assert res["mode"] == "keyword" and res["invoices"]


@pytest.mark.django_db
def test_query_required(api):
    assert api.get(URL).status_code == 400
