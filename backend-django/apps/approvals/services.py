import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.audit.services import record_event
from apps.accounts.models import Role
from apps.approvals.models import InvoiceApproval
from apps.approvals.repositories import ApprovalRepository
from apps.core.exceptions import ConflictError
from apps.invoices.models import Invoice
from apps.invoices.repositories import InvoiceRepository
from apps.matching.repositories import MatchingRuleRepository

logger = logging.getLogger(__name__)

# Who may decide each approval level. Level 2 is reserved for administrators (senior sign-off).
ROLES_BY_LEVEL = {1: {Role.APPROVER, Role.ADMIN}, 2: {Role.ADMIN}}


class ApprovalService:
    @staticmethod
    def required_levels(total: Decimal) -> list:
        threshold = MatchingRuleRepository.get_active().second_approval_threshold
        return [1, 2] if total > threshold else [1]

    @staticmethod
    @transaction.atomic
    def submit_for_approval(invoice: Invoice, *, actor) -> Invoice:
        if invoice.status != Invoice.Status.MATCHED:
            raise ConflictError("Only matched invoices can be sent for approval.")
        levels = ApprovalService.required_levels(invoice.total_amount)
        ApprovalRepository.create_levels(invoice, levels)
        InvoiceRepository.save(invoice, status=Invoice.Status.PENDING_APPROVAL)
        logger.info("Invoice %s sent for approval (levels=%s) by user id=%s", invoice.invoice_number, levels, actor.pk)
        record_event(actor, "invoice.sent_for_approval", "invoice", invoice.pk,
                     f"Invoice {invoice.invoice_number} sent for approval", {"levels": levels})
        return InvoiceRepository.get(invoice.pk)

    @staticmethod
    @transaction.atomic
    def decide(invoice_id: int, *, actor, approve: bool, comment: str = "") -> Invoice:
        invoice = ApprovalRepository.lock_invoice(invoice_id)
        if invoice is None:
            raise NotFound("Invoice not found.")
        if invoice.status != Invoice.Status.PENDING_APPROVAL:
            raise ConflictError(f"An invoice in {invoice.status} status is not awaiting approval.")

        step = ApprovalRepository.current_pending(invoice)
        if actor.role not in ROLES_BY_LEVEL[step.level]:
            raise PermissionDenied(f"Level {step.level} approval requires one of: {', '.join(sorted(ROLES_BY_LEVEL[step.level]))}.")
        # Segregation of duties: nobody approves what they submitted, and level 2 must be a different person.
        if invoice.submitted_by_id == actor.pk:
            raise PermissionDenied("You cannot approve an invoice that you submitted.")
        if actor.pk in ApprovalRepository.earlier_approver_ids(invoice, step.level):
            raise PermissionDenied("A different person must give the next level of approval.")

        now = timezone.now()
        if approve:
            ApprovalRepository.save(step, decision=InvoiceApproval.Decision.APPROVED, approver=actor, comment=comment, decided_at=now)
            record_event(actor, "invoice.approved_level", "invoice", invoice.pk,
                         f"Level {step.level} approved", {"level": step.level, "comment": comment})
            if ApprovalRepository.pending_count(invoice) == 0:
                InvoiceRepository.save(invoice, status=Invoice.Status.APPROVED)
                logger.info("Invoice %s fully approved", invoice.invoice_number)
        else:
            ApprovalRepository.save(step, decision=InvoiceApproval.Decision.DECLINED, approver=actor, comment=comment, decided_at=now)
            ApprovalRepository.cancel_remaining(invoice)
            InvoiceRepository.save(invoice, status=Invoice.Status.REJECTED, rejection_reason=comment)
            logger.info("Invoice %s declined at level %s by user id=%s", invoice.invoice_number, step.level, actor.pk)
            record_event(actor, "invoice.declined", "invoice", invoice.pk,
                         f"Invoice {invoice.invoice_number} declined at level {step.level}", {"level": step.level, "reason": comment})
        return InvoiceRepository.get(invoice.pk)

    @staticmethod
    def queue_for(user):
        """Approval steps this user is currently allowed to act on."""
        steps = ApprovalRepository.active_steps().exclude(invoice__submitted_by=user)
        eligible = [s for s in steps if user.role in ROLES_BY_LEVEL[s.level]]
        return [s for s in eligible if user.pk not in ApprovalRepository.earlier_approver_ids(s.invoice, s.level)]
