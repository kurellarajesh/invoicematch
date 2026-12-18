"""Parses and validates an invoice CSV: one row per invoice line.

Columns (header names are case-insensitive):
  required: invoice_number, purchase_order_id, invoice_date, po_line_id, quantity, unit_price
  optional: due_date, tax_amount, description

Rows sharing the same invoice_number and purchase_order_id form one invoice. An invoice is all-or-nothing:
if any of its rows is invalid the whole invoice is reported as failed, but other invoices in the file are
unaffected.
"""
import csv
import io
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from app.schemas import InvoiceDraft, InvoiceFailure, LineDraft, ParseResult

REQUIRED = ("invoice_number", "purchase_order_id", "invoice_date", "po_line_id", "quantity", "unit_price")


class CsvFormatError(Exception):
    """The file as a whole is unusable (bad encoding, missing columns, too large...)."""


class _Row(BaseModel):
    invoice_number: str = Field(min_length=1, max_length=50)
    purchase_order_id: int = Field(gt=0)
    invoice_date: date
    due_date: Optional[date] = None
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    po_line_id: int = Field(gt=0)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    description: str = Field(default="", max_length=255)


def _clean(raw: dict) -> dict:
    """Strip whitespace and treat blank cells as 'not provided'."""
    cleaned = {}
    for key, value in raw.items():
        value = (value or "").strip()
        if value != "":
            cleaned[key] = value
    return cleaned


def _describe(exc: ValidationError) -> list:
    return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]


def parse_invoice_csv(content: bytes, *, max_rows: int = 500) -> ParseResult:
    try:
        text = content.decode("utf-8-sig")  # utf-8-sig also strips the BOM that Excel adds
    except UnicodeDecodeError:
        raise CsvFormatError("The file must be UTF-8 encoded text (CSV).")
    if not text.strip():
        raise CsvFormatError("The file is empty.")

    reader = csv.DictReader(io.StringIO(text))
    reader.fieldnames = [(name or "").strip().lower() for name in (reader.fieldnames or [])]
    missing = [col for col in REQUIRED if col not in reader.fieldnames]
    if missing:
        raise CsvFormatError(f"Missing required column(s): {', '.join(missing)}.")

    rows = [(number, _clean(raw)) for number, raw in enumerate(reader, start=2) if any((v or "").strip() for v in raw.values())]
    if not rows:
        raise CsvFormatError("The file has a header but no data rows.")
    if len(rows) > max_rows:
        raise CsvFormatError(f"The file has {len(rows)} rows; the limit is {max_rows}.")

    groups = defaultdict(list)  # (invoice number, PO) -> [(row number, parsed row or None, errors)]
    for number, raw in rows:
        key = (raw.get("invoice_number", "").upper(), raw.get("purchase_order_id", ""))
        try:
            groups[key].append((number, _Row.model_validate(raw), []))
        except ValidationError as exc:
            groups[key].append((number, None, [f"Row {number}: {m}" for m in _describe(exc)]))

    result = ParseResult()
    for (invoice_number, _po), items in groups.items():
        label = invoice_number or f"(row {items[0][0]})"
        errors = [e for _, _, errs in items for e in errs]
        parsed = [(n, r) for n, r, _ in items if r is not None]

        if not errors:
            errors += _consistency_errors(parsed)
        if errors:
            result.invalid.append(InvoiceFailure(invoice_number=label, errors=errors))
            continue

        first = parsed[0][1]
        result.valid.append(
            InvoiceDraft(
                invoice_number=invoice_number,
                purchase_order=first.purchase_order_id,
                invoice_date=first.invoice_date,
                due_date=first.due_date,
                tax_amount=first.tax_amount,
                lines=[LineDraft(po_line=r.po_line_id, quantity=r.quantity, unit_price=r.unit_price,
                                 description=r.description) for _, r in parsed],
                source_rows=[n for n, _ in parsed],
            )
        )
    return result


def _consistency_errors(parsed: list) -> list:
    """Header-level values must agree across every row of the same invoice."""
    errors = []
    first_row, first = parsed[0]
    for field in ("invoice_date", "due_date", "tax_amount"):
        for number, row in parsed[1:]:
            if getattr(row, field) != getattr(first, field):
                errors.append(f"Row {number}: {field} differs from row {first_row}; it must be the same on every row of an invoice.")
    seen = {}
    for number, row in parsed:
        if row.po_line_id in seen:
            errors.append(f"Row {number}: po_line_id {row.po_line_id} is repeated (first seen on row {seen[row.po_line_id]}).")
        seen.setdefault(row.po_line_id, number)
    return errors
