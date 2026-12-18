from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class LineDraft(BaseModel):
    po_line: int
    quantity: Decimal
    unit_price: Decimal
    description: str = ""


class InvoiceDraft(BaseModel):
    """A fully validated invoice, ready to be sent to the Django API."""

    invoice_number: str
    purchase_order: int
    invoice_date: date
    due_date: Optional[date] = None
    tax_amount: Decimal = Decimal("0")
    lines: list[LineDraft]
    source_rows: list[int] = Field(default_factory=list)

    def to_payload(self) -> dict:
        payload = {
            "invoice_number": self.invoice_number,
            "purchase_order": self.purchase_order,
            "invoice_date": self.invoice_date.isoformat(),
            "tax_amount": str(self.tax_amount),
            "lines": [
                {"po_line": l.po_line, "quantity": str(l.quantity), "unit_price": str(l.unit_price),
                 **({"description": l.description} if l.description else {})}
                for l in self.lines
            ],
        }
        if self.due_date:
            payload["due_date"] = self.due_date.isoformat()
        return payload


class InvoiceFailure(BaseModel):
    invoice_number: str
    errors: list[str]


class ParseResult(BaseModel):
    valid: list[InvoiceDraft] = Field(default_factory=list)
    invalid: list[InvoiceFailure] = Field(default_factory=list)


class InvoiceOutcome(BaseModel):
    invoice_number: str
    status: str  # "created" | "failed"
    invoice_id: Optional[int] = None
    match_status: Optional[str] = None  # set when auto_match is requested and the invoice was created
    errors: list[str] = Field(default_factory=list)


class ImportReport(BaseModel):
    total_invoices: int
    created: int
    failed: int
    results: list[InvoiceOutcome]
