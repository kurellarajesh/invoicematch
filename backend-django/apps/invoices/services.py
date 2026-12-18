import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import record_event
from apps.core.exceptions import ConflictError
from apps.invoices.models import Invoice
from apps.invoices.repositories import InvoiceRepository
from apps.procurement.models import PurchaseOrder

logger = logging.getLogger(__name__)

BILLABLE_PO_STATUSES = (
    PurchaseOrder.Status.ISSUED,
    PurchaseOrder.Status.PARTIALLY_RECEIVED,
    PurchaseOrder.Status.FULLY_RECEIVED,
)


class InvoiceService:
    @staticmethod
    @transaction.atomic
    def submit(*, actor, purchase_order: PurchaseOrder, lines: list, invoice_number: str, **data) -> Invoice:
        if purchase_order.status not in BILLABLE_PO_STATUSES:
            raise ConflictError(f"Invoices cannot be submitted against a {purchase_order.status} purchase order.")
        vendor = purchase_order.vendor  # the vendor always comes from the PO, so they can never disagree

        if InvoiceRepository.number_exists(vendor.pk, invoice_number):
            raise ConflictError(f"Invoice {invoice_number} from {vendor.name} has already been submitted.")

        po_lines = {line.pk: line for line in purchase_order.lines.all()}
        for item in lines:
            po_line = po_lines.get(item["po_line"].pk)
            if po_line is None:
                raise ValidationError({"lines": [f"Line {item['po_line'].pk} does not belong to {purchase_order.po_number}."]})
            item.setdefault("description", po_line.description)
            item["description"] = item["description"] or po_line.description

        data.setdefault("due_date", data["invoice_date"] + timedelta(days=vendor.payment_terms_days))
        data["due_date"] = data["due_date"] or data["invoice_date"] + timedelta(days=vendor.payment_terms_days)
        data.setdefault("currency", purchase_order.currency)

        invoice = InvoiceRepository.create(
            invoice_number=invoice_number, vendor=vendor, purchase_order=purchase_order, submitted_by=actor,
            created_at=timezone.now(), **data,
        )
        InvoiceRepository.add_lines(invoice, lines)
        logger.info("Invoice %s submitted for %s by user id=%s", invoice.invoice_number, purchase_order.po_number, actor.pk)
        record_event(actor, "invoice.submitted", "invoice", invoice.pk,
                     f"Invoice {invoice.invoice_number} submitted against {purchase_order.po_number}",
                     {"vendor": vendor.name, "po": purchase_order.po_number})
        return InvoiceRepository.get(invoice.pk)


class InvoiceRejectService:
    REJECTABLE = (Invoice.Status.SUBMITTED, Invoice.Status.EXCEPTION)

    @staticmethod
    def reject(invoice: Invoice, *, actor, reason: str) -> Invoice:
        """Reject an invoice that cannot be paid as billed. Its quantities stop counting as billed."""
        if invoice.status not in InvoiceRejectService.REJECTABLE:
            raise ConflictError(f"An invoice in {invoice.status} status cannot be rejected here.")
        InvoiceRepository.save(invoice, status=Invoice.Status.REJECTED, rejection_reason=reason)
        logger.info("Invoice %s rejected by user id=%s", invoice.invoice_number, actor.pk)
        record_event(actor, "invoice.rejected", "invoice", invoice.pk,
                     f"Invoice {invoice.invoice_number} rejected", {"reason": reason})
        return InvoiceRepository.get(invoice.pk)
