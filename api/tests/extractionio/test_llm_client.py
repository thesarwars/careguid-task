import anthropic
import httpx2 as httpx
import pytest

from extractionio.django_rest.helpers import llm_client
from extractionio.django_rest.helpers.errors import ExtractionError
from extractionio.django_rest.helpers.prompts import SYSTEM_PROMPT
from tests.extractionio.fakes import FakeClient, fake_message, invoice_json

PAGES = [(1, "INVOICE INV-2024-001 ...")]


@pytest.fixture
def use_client(monkeypatch):
    def install(*messages):
        client = FakeClient(messages)
        monkeypatch.setattr(llm_client, "get_client", lambda: client)
        return client
    return install


def test_request_shape(use_client, settings):
    settings.ANTHROPIC_MODEL = "claude-sonnet-5-5"
    client = use_client(fake_message({"invoices": [invoice_json()]}))
    result = llm_client.extract_with_claude(PAGES, "a.pdf")

    call = client.calls[0]
    assert call["model"] == "claude-sonnet-5-5"
    assert call["fallbacks"] == "default" and llm_client.FALLBACK_BETA in call["betas"]
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert call["system"][0]["text"] == SYSTEM_PROMPT
    assert call["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "=== PAGE 1 ===" in call["messages"][0]["content"]
    assert "temperature" not in call and "thinking" not in call
    assert result.response.invoices[0].invoice_number == "INV-2024-001"
    assert result.cache_read_tokens == 900 and not result.fell_back


def test_nulls_are_preserved(use_client):
    use_client(fake_message({"invoices": [invoice_json(customer_name=None, tax=None)]}))
    inv = llm_client.extract_with_claude(PAGES, "a.pdf").response.invoices[0]
    assert inv.customer_name is None and inv.tax is None


def test_refusal_raises(use_client):
    use_client(fake_message({"invoices": []}, stop_reason="refusal"))
    with pytest.raises(ExtractionError, match="declined") as exc:
        llm_client.extract_with_claude(PAGES, "a.pdf")
    assert not exc.value.retryable


def test_truncated_output_raises(use_client):
    use_client(fake_message({"invoices": []}, stop_reason="max_tokens"))
    with pytest.raises(ExtractionError, match="truncated"):
        llm_client.extract_with_claude(PAGES, "a.pdf")


def test_schema_mismatch_is_retryable(use_client):
    use_client(fake_message({"invoices": [{"total": "not-a-number"}]}))
    with pytest.raises(ExtractionError) as exc:
        llm_client.extract_with_claude(PAGES, "a.pdf")
    assert exc.value.retryable


def test_fallback_detected(use_client):
    use_client(fake_message({"invoices": []}, model="claude-sonnet-5",
                            iterations=[type("I", (), {"type": "fallback_message"})()]))
    assert llm_client.extract_with_claude(PAGES, "a.pdf").fell_back


@pytest.mark.parametrize("exc,retryable", [
    (anthropic.RateLimitError("slow down", response=httpx.Response(429, request=httpx.Request("POST", "http://x")), body=None), True),
    (anthropic.InternalServerError("boom", response=httpx.Response(500, request=httpx.Request("POST", "http://x")), body=None), True),
    (anthropic.AuthenticationError("bad key", response=httpx.Response(401, request=httpx.Request("POST", "http://x")), body=None), False),
    (anthropic.APIConnectionError(request=httpx.Request("POST", "http://x")), True),
])
def test_api_errors_mapped(use_client, exc, retryable):
    use_client(exc)
    with pytest.raises(ExtractionError) as err:
        llm_client.extract_with_claude(PAGES, "a.pdf")
    assert err.value.retryable is retryable
