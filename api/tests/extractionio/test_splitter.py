from extractionio.django_rest.helpers.invoice_splitter import build_windows, merge_split_invoices
from extractionio.django_rest.helpers.schema import ExtractedInvoice, ExtractedLineItem, FieldConfidence


def test_windows_respect_char_and_page_limits():
    pages = [(i, "x" * 100) for i in range(1, 11)]
    windows = build_windows(pages, max_chars=350, max_pages=12)
    assert [len(w) for w in windows] == [3, 3, 3, 1]
    assert build_windows(pages, max_chars=10_000, max_pages=4)[0][-1][0] == 4


def test_windows_skip_blank_pages_and_split_giant_page():
    windows = build_windows([(1, "   "), (2, "y" * 250)], max_chars=100, max_pages=5)
    assert [w[0][0] for w in windows] == [2, 2, 2]


def test_windows_cut_at_invoice_boundary():
    pages = [(1, "a" * 70), (2, "Invoice No: INV-77 " + "b" * 20), (3, "c" * 10)]
    windows = build_windows(pages, max_chars=100, max_pages=10)
    assert [p[0] for p in windows[0]] == [1]


def inv(number, start, end, total=None, notes=None, items=0):
    return ExtractedInvoice(
        invoice_number=number, page_start=start, page_end=end, total=total, notes=notes,
        line_items=[ExtractedLineItem(description=f"i{n}") for n in range(items)],
        confidence=FieldConfidence(invoice_number=0.9, total=0.9 if total else 0.0),
    )


def test_merge_same_invoice_across_windows():
    merged = merge_split_invoices([inv("A", 1, 3, items=2), inv("A", 4, 5, total=100, items=1)])
    assert len(merged) == 1
    assert (merged[0].page_start, merged[0].page_end, merged[0].total) == (1, 5, 100)
    assert len(merged[0].line_items) == 3


def test_continuation_fragment_without_number_is_merged():
    merged = merge_split_invoices([inv("B", 1, 2, notes="continues on next page"), inv(None, 3, 3, total=9)])
    assert len(merged) == 1 and merged[0].total == 9


def test_distinct_invoices_not_merged():
    assert len(merge_split_invoices([inv("A", 1, 1), inv("B", 2, 2), inv("A", 9, 9)])) == 3
