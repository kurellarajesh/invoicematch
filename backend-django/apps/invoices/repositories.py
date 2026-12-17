from typing import Optional

from django.db.models import Q

from apps.invoices.models import Invoice, InvoiceLine


class InvoiceRepository:
    @staticmethod
    def _base():
        return Invoice.objects.select_related("vendor", "purchase_order").prefetch_related("lines")

    @staticmethod
    def list(*, status: str = "", vendor_id: Optional[int] = None, po_id: Optional[int] = None, search: str = ""):
        qs = InvoiceRepository._base()
        if status:
            qs = qs.filter(status=status)
        if vendor_id:
            qs = qs.filter(vendor_id=vendor_id)
        if po_id:
            qs = qs.filter(purchase_order_id=po_id)
        if search:
            qs = qs.filter(Q(invoice_number__icontains=search) | Q(vendor__name__icontains=search))
        return qs

    @staticmethod
    def get(invoice_id: int) -> Optional[Invoice]:
        return InvoiceRepository._base().filter(pk=invoice_id).first()

    @staticmethod
    def number_exists(vendor_id: int, invoice_number: str) -> bool:
        return Invoice.objects.filter(vendor_id=vendor_id, invoice_number__iexact=invoice_number).exists()

    @staticmethod
    def create(**fields) -> Invoice:
        return Invoice.objects.create(**fields)

    @staticmethod
    def add_lines(invoice: Invoice, lines: list) -> None:
        InvoiceLine.objects.bulk_create(
            [InvoiceLine(invoice=invoice, line_number=i, **line) for i, line in enumerate(lines, start=1)]
        )

    @staticmethod
    def save(invoice: Invoice, **fields) -> Invoice:
        for name, value in fields.items():
            setattr(invoice, name, value)
        invoice.save()
        return invoice
