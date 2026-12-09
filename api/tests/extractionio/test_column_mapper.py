from extractionio.django_rest.helpers.column_mapper import extract_from_table, map_columns


def test_map_columns_synonyms():
    mapping = map_columns(["Inv No", "Vendor", "Bill To", "Invoice Date", "Net", "VAT", "Grand Total", "CCY"])
    assert mapping == {"invoice_number": 0, "supplier_name": 1, "customer_name": 2, "invoice_date": 3,
                       "subtotal": 4, "tax": 5, "total": 6, "currency": 7}


def test_register_one_row_per_invoice():
    table = {"columns": ["Invoice Number", "Supplier", "Date", "Total", "Currency"],
             "rows": [["A-1", "Acme", "2024-01-05", "110.00", "usd"], ["A-2", "Acme", "2024-01-06", 50, "USD"],
                      [None, None, None, 160, None]]}
    result = extract_from_table(table, 1)
    assert [i.invoice_number for i in result.invoices] == ["A-1", "A-2"]
    first = result.invoices[0]
    assert first.total == 110.0 and first.currency == "USD" and first.invoice_date == "2024-01-05"
    assert first.confidence.total == 0.95 and first.confidence.customer_name == 0.0


def test_line_item_rows_grouped_by_invoice():
    table = {"columns": ["Invoice No", "Description", "Qty", "Unit Price", "Amount"],
             "rows": [["X1", "Widget", 2, 5, 10], ["X1", "Gadget", 1, 3, 3], ["X2", "Bolt", 10, 1, 10]]}
    invoices = extract_from_table(table, 2).invoices
    assert len(invoices) == 2
    assert [li.description for li in invoices[0].line_items] == ["Widget", "Gadget"]
    assert invoices[0].total is None  # 'Amount' is a line amount here, never promoted to a total


def test_unrecognised_sheet_returns_none():
    assert extract_from_table({"columns": ["Name", "Age"], "rows": [["a", 1]]}, 1) is None


def test_ambiguous_date_lowers_confidence():
    table = {"columns": ["Invoice", "Total", "Date"], "rows": [["Z", 1, "03/04/2024"]]}
    inv = extract_from_table(table, 1).invoices[0]
    assert inv.confidence.invoice_date == 0.5 and "ambiguous" in inv.notes
