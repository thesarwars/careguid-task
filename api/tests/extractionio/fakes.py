import json
from contextlib import contextmanager
from types import SimpleNamespace


def invoice_json(**overrides):
    base = {
        "page_start": 1, "page_end": 1, "invoice_number": "INV-2024-001", "invoice_date": "2024-03-15",
        "supplier_name": "Acme Supplies Ltd", "customer_name": "Globex Corporation",
        "subtotal": 100.0, "tax": 10.0, "total": 110.0, "currency": "USD",
        "line_items": [{"description": "Widget A", "quantity": 2, "unit_price": 50.0, "amount": 100.0}],
        "confidence": {k: 0.95 for k in ("invoice_number", "invoice_date", "supplier_name", "customer_name",
                                          "subtotal", "tax", "total", "currency", "line_items")},
        "notes": None,
    }
    base.update(overrides)
    return base


def fake_message(payload: dict, stop_reason="end_turn", model="claude-sonnet-5-5", iterations=None):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=json.dumps(payload))],
        stop_reason=stop_reason,
        stop_details=SimpleNamespace(category="cyber") if stop_reason == "refusal" else None,
        model=model,
        usage=SimpleNamespace(input_tokens=1200, output_tokens=300, cache_read_input_tokens=900,
                              iterations=iterations),
        _request_id="req_test",
    )


class FakeClient:
    """Mimics client.beta.messages.stream(...) and records the request kwargs."""

    def __init__(self, messages):
        self._messages = list(messages)
        self.calls: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))

    @contextmanager
    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        item = self._messages.pop(0) if len(self._messages) > 1 else self._messages[0]
        if isinstance(item, Exception):
            raise item
        yield SimpleNamespace(get_final_message=lambda: item)
