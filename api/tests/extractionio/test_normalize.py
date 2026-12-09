import datetime as dt
from decimal import Decimal

import pytest

from extractionio.django_rest.helpers.normalize import normalize_currency, parse_amount, parse_date


@pytest.mark.parametrize("raw,expected", [
    ("1,234.56", "1234.56"), ("1.234,56", "1234.56"), ("$1,234.56", "1234.56"), ("12,50", "12.50"),
    ("1,234", "1234"), ("(12.00)", "-12.00"), ("-5", "-5"), (110, "110"), (99.995, "99.995"),
    ("€ 2.000.000", "2000000"), ("USD 10.5", "10.5"),
])
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", [None, "", "n/a", "abc", True])
def test_parse_amount_rejects_non_numbers(raw):
    assert parse_amount(raw) is None


@pytest.mark.parametrize("raw,expected,ambiguous", [
    ("2024-03-15", dt.date(2024, 3, 15), False),
    ("15/03/2024", dt.date(2024, 3, 15), False),
    ("03/15/2024", dt.date(2024, 3, 15), False),
    ("03/04/2024", dt.date(2024, 4, 3), True),
    ("15 March 2024", dt.date(2024, 3, 15), False),
    ("Mar 5, 2024", dt.date(2024, 3, 5), False),
    ("2024-03-15T10:00:00", dt.date(2024, 3, 15), False),
])
def test_parse_date(raw, expected, ambiguous):
    assert parse_date(raw) == (expected, ambiguous)


def test_parse_date_invalid():
    assert parse_date("31/31/2024") == (None, False)
    assert parse_date("not a date") == (None, False)


@pytest.mark.parametrize("raw,expected", [("usd", "USD"), ("€", "EUR"), ("US$", "USD"), ("XYZ", None), ("", None)])
def test_currency(raw, expected):
    assert normalize_currency(raw) == expected


@pytest.mark.parametrize("text,number", [
    ("Invoice Number: INV-2024-001", "INV-2024-001"),
    ("INVOICE INV-0007  Supplier: Acme", "INV-0007"),
    ("Invoice #: 55012", "55012"),
    ("Tax Invoice No. A/123", "A/123"),
    ("Invoice Date: 2024-03-15\nInvoice No: X9", "X9"),
])
def test_rule_based_invoice_number(text, number):
    from extractionio.django_rest.helpers.rule_based import extract_with_rules

    assert extract_with_rules([(1, text + "\nTotal: 10.00")]).invoices[0].invoice_number == number
