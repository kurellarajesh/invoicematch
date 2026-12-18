"""Three-way matching engine.

Compares what a vendor billed (invoice) against what was ordered (purchase order) and what actually
arrived (goods receipts). This module is deliberately pure Python: no Django, no database. It takes plain
data in and returns a decision, so the rules are easy to unit-test and reusable from other services.

Rules applied per invoice line
------------------------------
PRICE_VARIANCE          invoiced unit price differs from the PO unit price by more than the price tolerance
NOT_RECEIVED            nothing has been received for this PO line yet
QTY_EXCEEDS_RECEIVED    cumulative invoiced quantity is more than the received quantity (+ tolerance)
QTY_EXCEEDS_ORDERED     cumulative invoiced quantity is more than the ordered quantity (+ tolerance)

Header rule
-----------
INVOICE_BEFORE_PO       the invoice is dated before the purchase order was raised
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Optional

ZERO = Decimal("0")
HUNDRED = Decimal("100")


class MatchStatus:
    MATCHED = "MATCHED"
    EXCEPTION = "EXCEPTION"


@dataclass(frozen=True)
class Tolerance:
    """Allowed variance, as percentages."""

    quantity_pct: Decimal = Decimal("2.0")
    price_pct: Decimal = Decimal("1.0")


@dataclass(frozen=True)
class LineFacts:
    """Everything the engine needs to know about one invoice line."""

    line_number: int
    invoiced_qty: Decimal
    invoice_unit_price: Decimal
    po_unit_price: Decimal
    po_qty: Decimal
    received_qty: Decimal
    previously_invoiced_qty: Decimal = ZERO  # quantity already claimed by earlier invoices that passed matching


@dataclass(frozen=True)
class Discrepancy:
    code: str
    message: str
    line_number: Optional[int] = None
    expected: str = ""
    actual: str = ""


@dataclass
class MatchOutcome:
    status: str
    discrepancies: list = field(default_factory=list)

    @property
    def is_match(self) -> bool:
        return self.status == MatchStatus.MATCHED


def _fmt(value: Decimal) -> str:
    return f"{value.normalize():f}" if value == value.to_integral() else f"{value:f}".rstrip("0").rstrip(".")


def _pct_diff(actual: Decimal, expected: Decimal) -> Decimal:
    if expected == ZERO:
        return ZERO if actual == ZERO else HUNDRED * 100  # any price against a free item is a big variance
    return abs(actual - expected) / expected * HUNDRED


def check_line(line: LineFacts, tolerance: Tolerance) -> list:
    found = []
    n = line.line_number

    # 1. Price check (invoice vs PO)
    if _pct_diff(line.invoice_unit_price, line.po_unit_price) > tolerance.price_pct:
        found.append(
            Discrepancy(
                "PRICE_VARIANCE",
                f"Line {n}: unit price {_fmt(line.invoice_unit_price)} differs from PO price "
                f"{_fmt(line.po_unit_price)} by more than {_fmt(tolerance.price_pct)}%.",
                n, _fmt(line.po_unit_price), _fmt(line.invoice_unit_price),
            )
        )

    cumulative = line.previously_invoiced_qty + line.invoiced_qty
    qty_factor = Decimal(1) + tolerance.quantity_pct / HUNDRED

    # 2. Receipt check (invoice vs goods receipts)
    if line.received_qty == ZERO:
        found.append(
            Discrepancy(
                "NOT_RECEIVED", f"Line {n}: no goods have been received against this PO line.",
                n, "0", _fmt(cumulative),
            )
        )
    elif cumulative > line.received_qty * qty_factor:
        found.append(
            Discrepancy(
                "QTY_EXCEEDS_RECEIVED",
                f"Line {n}: billed quantity {_fmt(cumulative)} (including earlier invoices) exceeds "
                f"received quantity {_fmt(line.received_qty)}.",
                n, _fmt(line.received_qty), _fmt(cumulative),
            )
        )

    # 3. Over-billing check (invoice vs PO)
    if cumulative > line.po_qty * qty_factor:
        found.append(
            Discrepancy(
                "QTY_EXCEEDS_ORDERED",
                f"Line {n}: billed quantity {_fmt(cumulative)} exceeds ordered quantity {_fmt(line.po_qty)}.",
                n, _fmt(line.po_qty), _fmt(cumulative),
            )
        )
    return found


def match_invoice(
    lines: list, tolerance: Tolerance = Tolerance(), *, invoice_date: Optional[date] = None, po_date: Optional[date] = None
) -> MatchOutcome:
    discrepancies = []
    if invoice_date and po_date and invoice_date < po_date:
        discrepancies.append(
            Discrepancy(
                "INVOICE_BEFORE_PO",
                f"Invoice is dated {invoice_date.isoformat()}, before the PO date {po_date.isoformat()}.",
                None, po_date.isoformat(), invoice_date.isoformat(),
            )
        )
    for line in lines:
        discrepancies.extend(check_line(line, tolerance))

    status = MatchStatus.EXCEPTION if discrepancies else MatchStatus.MATCHED
    return MatchOutcome(status=status, discrepancies=discrepancies)
