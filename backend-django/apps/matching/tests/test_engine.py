from datetime import date
from decimal import Decimal as D

from apps.matching.engine import LineFacts, MatchStatus, Tolerance, match_invoice

TOL = Tolerance(quantity_pct=D("2"), price_pct=D("1"))


def line(**overrides):
    base = dict(
        line_number=1, invoiced_qty=D("100"), invoice_unit_price=D("50.00"),
        po_unit_price=D("50.00"), po_qty=D("100"), received_qty=D("100"),
    )
    base.update(overrides)
    return LineFacts(**base)


def codes(outcome):
    return [d.code for d in outcome.discrepancies]


def test_perfect_match():
    outcome = match_invoice([line()], TOL)
    assert outcome.status == MatchStatus.MATCHED and outcome.is_match
    assert outcome.discrepancies == []


def test_price_within_tolerance_matches():
    assert match_invoice([line(invoice_unit_price=D("50.40"))], TOL).is_match  # +0.8%


def test_price_over_tolerance_is_flagged():
    outcome = match_invoice([line(invoice_unit_price=D("52.00"))], TOL)  # +4%
    assert codes(outcome) == ["PRICE_VARIANCE"]
    d = outcome.discrepancies[0]
    assert (d.expected, d.actual, d.line_number) == ("50", "52", 1)


def test_price_decrease_beyond_tolerance_is_also_flagged():
    assert codes(match_invoice([line(invoice_unit_price=D("45.00"))], TOL)) == ["PRICE_VARIANCE"]


def test_zero_priced_po_line_with_a_price_is_flagged():
    assert "PRICE_VARIANCE" in codes(match_invoice([line(po_unit_price=D("0"))], TOL))


def test_quantity_within_tolerance_matches():
    # 101.5 billed against 100 received/ordered is +1.5%, inside the 2% tolerance.
    assert match_invoice([line(invoiced_qty=D("101.5"))], TOL).is_match


def test_billing_more_than_received_is_flagged():
    outcome = match_invoice([line(received_qty=D("60"), invoiced_qty=D("100"))], TOL)
    assert codes(outcome) == ["QTY_EXCEEDS_RECEIVED"]


def test_nothing_received_gets_its_own_code():
    outcome = match_invoice([line(received_qty=D("0"))], TOL)
    assert "NOT_RECEIVED" in codes(outcome)
    assert "QTY_EXCEEDS_RECEIVED" not in codes(outcome)


def test_billing_more_than_ordered_is_flagged():
    outcome = match_invoice([line(po_qty=D("100"), received_qty=D("150"), invoiced_qty=D("130"))], TOL)
    assert codes(outcome) == ["QTY_EXCEEDS_ORDERED"]


def test_previous_invoices_count_towards_the_total():
    # 60 already billed + 50 now = 110 against 100 received: a double-billing attempt.
    outcome = match_invoice([line(previously_invoiced_qty=D("60"), invoiced_qty=D("50"))], TOL)
    assert set(codes(outcome)) == {"QTY_EXCEEDS_RECEIVED", "QTY_EXCEEDS_ORDERED"}


def test_partial_billing_of_a_partial_receipt_matches():
    assert match_invoice([line(received_qty=D("40"), invoiced_qty=D("40"), po_qty=D("100"))], TOL).is_match


def test_multiple_lines_report_each_problem_with_its_line_number():
    lines = [line(line_number=1), line(line_number=2, invoice_unit_price=D("80")), line(line_number=3, received_qty=D("0"))]
    outcome = match_invoice(lines, TOL)
    assert [(d.code, d.line_number) for d in outcome.discrepancies] == [("PRICE_VARIANCE", 2), ("NOT_RECEIVED", 3)]
    assert outcome.status == MatchStatus.EXCEPTION


def test_invoice_dated_before_po_is_flagged():
    outcome = match_invoice([line()], TOL, invoice_date=date(2026, 1, 1), po_date=date(2026, 1, 10))
    assert codes(outcome) == ["INVOICE_BEFORE_PO"]
    assert match_invoice([line()], TOL, invoice_date=date(2026, 1, 10), po_date=date(2026, 1, 10)).is_match


def test_tolerance_is_configurable():
    strict = Tolerance(quantity_pct=D("0"), price_pct=D("0"))
    assert codes(match_invoice([line(invoice_unit_price=D("50.01"))], strict)) == ["PRICE_VARIANCE"]
    loose = Tolerance(quantity_pct=D("10"), price_pct=D("10"))
    assert match_invoice([line(invoice_unit_price=D("54"), invoiced_qty=D("109"))], loose).is_match


def test_messages_are_human_readable():
    msg = match_invoice([line(invoice_unit_price=D("52.00"))], TOL).discrepancies[0].message
    assert "Line 1" in msg and "52" in msg and "50" in msg
