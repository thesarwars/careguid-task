"""Arithmetic consistency: subtotal + tax = total, sum(line items) = subtotal, qty x price = amount."""

from decimal import Decimal

from django.conf import settings

from extractionio.models import Invoice
from validationio.choices import IssueSeverity, RuleCode

from .types import Issue


def tolerance_for(amount: Decimal | None) -> Decimal:
    """Absolute cent tolerance plus a small relative allowance for per-line rounding."""
    absolute = Decimal(str(settings.VALIDATION_ABS_TOLERANCE))
    relative = Decimal(str(settings.VALIDATION_REL_TOLERANCE))
    return max(absolute, abs(amount or 0) * relative)


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= tolerance_for(max(abs(a), abs(b)))


def check_totals(invoice: Invoice, items: list) -> list[Issue]:
    issues: list[Issue] = []
    sub, tax, total = invoice.subtotal, invoice.tax, invoice.total

    if sub is not None and tax is not None and total is not None and not _close(sub + tax, total):
        issues.append(Issue(
            RuleCode.TOTAL_MISMATCH, IssueSeverity.ERROR,
            f"Subtotal {sub} + tax {tax} = {sub + tax}, but total is {total}.",
            field="total",
            details={"expected": str(sub + tax), "actual": str(total), "difference": str(total - sub - tax)},
        ))

    amounts = [i.amount for i in items if i.amount is not None]
    if amounts:
        line_sum = sum(amounts, Decimal("0"))
        if sub is not None:
            target, target_field = sub, "subtotal"
        elif total is not None and (tax is None or tax == 0):
            target, target_field = total, "total"
        else:
            target, target_field = None, ""
        if target is not None and not _close(line_sum, target):
            issues.append(Issue(
                RuleCode.LINE_ITEMS_MISMATCH, IssueSeverity.ERROR,
                f"Line items sum to {line_sum}, but {target_field} is {target}.",
                field=target_field,
                details={"line_sum": str(line_sum), target_field: str(target),
                         "difference": str(target - line_sum), "items_with_amount": len(amounts),
                         "items_total": len(items)},
            ))

    for item in items:
        if item.quantity is None or item.unit_price is None or item.amount is None:
            continue
        expected = item.quantity * item.unit_price
        if not _close(expected, item.amount):
            issues.append(Issue(
                RuleCode.LINE_ITEM_MATH, IssueSeverity.WARNING,
                f"Line {item.position}: {item.quantity} x {item.unit_price} = {expected.normalize()}, "
                f"but amount is {item.amount.normalize()}.",
                field=f"line_items[{item.position}]",
                details={"position": item.position, "expected": str(expected), "actual": str(item.amount)},
            ))
    return issues
