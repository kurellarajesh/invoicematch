from typing import Optional

from django.db.models import Exists, OuterRef

from apps.approvals.models import InvoiceApproval
from apps.invoices.models import Invoice


class ApprovalRepository:
    @staticmethod
    def create_levels(invoice: Invoice, levels: list) -> None:
        InvoiceApproval.objects.bulk_create([InvoiceApproval(invoice=invoice, level=lv) for lv in levels])

    @staticmethod
    def for_invoice(invoice_id: int):
        return InvoiceApproval.objects.filter(invoice_id=invoice_id).select_related("approver")

    @staticmethod
    def current_pending(invoice: Invoice) -> Optional[InvoiceApproval]:
        return invoice.approvals.filter(decision=InvoiceApproval.Decision.PENDING).order_by("level").first()

    @staticmethod
    def pending_count(invoice: Invoice) -> int:
        return invoice.approvals.filter(decision=InvoiceApproval.Decision.PENDING).count()

    @staticmethod
    def lock_invoice(invoice_id: int) -> Optional[Invoice]:
        return Invoice.objects.select_for_update().filter(pk=invoice_id).first()

    @staticmethod
    def earlier_approver_ids(invoice: Invoice, level: int) -> set:
        return set(
            invoice.approvals.filter(level__lt=level, decision=InvoiceApproval.Decision.APPROVED)
            .values_list("approver_id", flat=True)
        )

    @staticmethod
    def save(approval: InvoiceApproval, **fields) -> InvoiceApproval:
        for name, value in fields.items():
            setattr(approval, name, value)
        approval.save()
        return approval

    @staticmethod
    def cancel_remaining(invoice: Invoice) -> None:
        invoice.approvals.filter(decision=InvoiceApproval.Decision.PENDING).update(
            decision=InvoiceApproval.Decision.CANCELLED
        )

    @staticmethod
    def active_steps():
        """Pending approvals that are next in line for their invoice (no lower level still pending)."""
        lower_pending = InvoiceApproval.objects.filter(
            invoice=OuterRef("invoice"), decision=InvoiceApproval.Decision.PENDING, level__lt=OuterRef("level")
        )
        return (
            InvoiceApproval.objects.filter(decision=InvoiceApproval.Decision.PENDING)
            .exclude(Exists(lower_pending))
            .select_related("invoice", "invoice__vendor")
        )
