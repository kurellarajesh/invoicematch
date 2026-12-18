from decimal import Decimal

import pytest

from app.csv_parser import CsvFormatError, parse_invoice_csv

HEADER = "invoice_number,purchase_order_id,invoice_date,due_date,tax_amount,po_line_id,quantity,unit_price,description\n"


def csv_bytes(*rows, header=HEADER):
    return (header + "\n".join(rows) + "\n").encode()


def test_single_line_invoice():
    result = parse_invoice_csv(csv_bytes("INV-1,5,2026-01-15,2026-02-14,18.50,11,100,55.50,Steel"))
    assert result.invalid == []
    inv = result.valid[0]
    assert (inv.invoice_number, inv.purchase_order, inv.tax_amount) == ("INV-1", 5, Decimal("18.50"))
    assert inv.lines[0].quantity == Decimal("100") and inv.source_rows == [2]


def test_rows_with_same_invoice_are_grouped_into_one_invoice():
    result = parse_invoice_csv(csv_bytes(
        "INV-1,5,2026-01-15,,10,11,100,55.50,", "INV-1,5,2026-01-15,,10,12,40,380.00,", "INV-2,6,2026-01-16,,0,21,1,9.99,"))
    assert [i.invoice_number for i in result.valid] == ["INV-1", "INV-2"]
    assert len(result.valid[0].lines) == 2 and result.valid[0].source_rows == [2, 3]


def test_payload_uses_strings_for_money_and_dates():
    payload = parse_invoice_csv(csv_bytes("inv-1,5,2026-01-15,,0,11,100,55.50,Steel")).valid[0].to_payload()
    assert payload == {
        "invoice_number": "INV-1", "purchase_order": 5, "invoice_date": "2026-01-15", "tax_amount": "0",
        "lines": [{"po_line": 11, "quantity": "100", "unit_price": "55.50", "description": "Steel"}],
    }


def test_header_is_case_insensitive_and_bom_is_accepted():
    content = ("\ufeff" + HEADER.upper() + "INV-1,5,2026-01-15,,,11,1,1,\n").encode("utf-8")
    assert len(parse_invoice_csv(content).valid) == 1


def test_one_bad_row_fails_only_its_own_invoice():
    result = parse_invoice_csv(csv_bytes(
        "GOOD,5,2026-01-15,,,11,10,5,", "BAD,6,2026-01-15,,,21,10,5,", "BAD,6,2026-01-15,,,22,-3,5,"))
    assert [i.invoice_number for i in result.valid] == ["GOOD"]
    assert result.invalid[0].invoice_number == "BAD"
    assert any("Row 4" in e and "quantity" in e for e in result.invalid[0].errors)


@pytest.mark.parametrize("row,fragment", [
    ("INV,5,15/01/2026,,,11,1,1,", "invoice_date"),
    ("INV,abc,2026-01-15,,,11,1,1,", "purchase_order_id"),
    ("INV,5,2026-01-15,,,11,0,1,", "quantity"),
    ("INV,5,2026-01-15,,,11,1,-1,", "unit_price"),
    ("INV,5,2026-01-15,,,11,1.2345,1,", "quantity"),
    ("INV,5,2026-01-15,,-5,11,1,1,", "tax_amount"),
    (",5,2026-01-15,,,11,1,1,", "invoice_number"),
])
def test_invalid_values_are_reported_with_row_and_field(row, fragment):
    result = parse_invoice_csv(csv_bytes(row))
    assert result.valid == []
    assert fragment in " ".join(result.invalid[0].errors) and "Row 2" in result.invalid[0].errors[0]


def test_header_fields_must_agree_across_rows():
    result = parse_invoice_csv(csv_bytes("INV,5,2026-01-15,,,11,1,1,", "INV,5,2026-01-20,,,12,1,1,"))
    assert result.valid == [] and "invoice_date differs" in result.invalid[0].errors[0]


def test_repeated_po_line_in_an_invoice_is_rejected():
    result = parse_invoice_csv(csv_bytes("INV,5,2026-01-15,,,11,1,1,", "INV,5,2026-01-15,,,11,2,1,"))
    assert "repeated" in result.invalid[0].errors[0]


def test_blank_lines_are_ignored():
    result = parse_invoice_csv(csv_bytes("INV,5,2026-01-15,,,11,1,1,", ",,,,,,,,"))
    assert len(result.valid) == 1 and result.invalid == []


@pytest.mark.parametrize("content,message", [
    (b"", "empty"),
    (b"\xff\xfe\x00bad", "UTF-8"),
    (b"invoice_number,quantity\nX,1\n", "Missing required column"),
    (HEADER.encode(), "no data rows"),
])
def test_unusable_files_raise_a_format_error(content, message):
    with pytest.raises(CsvFormatError, match=message):
        parse_invoice_csv(content)


def test_row_limit_is_enforced():
    rows = [f"INV-{i},5,2026-01-15,,,11,1,1," for i in range(4)]
    with pytest.raises(CsvFormatError, match="limit is 3"):
        parse_invoice_csv(csv_bytes(*rows), max_rows=3)
