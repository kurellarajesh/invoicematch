import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.core.exceptions import ConflictError
from apps.invoices.models import Invoice
from apps.invoices.repositories import InvoiceRepository
from apps.matching.engine import LineFacts, Tolerance, match_invoice
from apps.matching.models import MatchException, MatchingRule
from apps.matching.repositories import MatchExceptionRepository, MatchingQueries, MatchingRuleRepository

logger = logging.getLogger(__name__)

MATCHABLE = (Invoice.Status.SUBMITTED, Invoice.Status.EXCEPTION)


def tolerance_from(rule: MatchingRule) -> Tolerance:
    return Tolerance(quantity_pct=Decimal(rule.quantity_tolerance_pct), price_pct=Decimal(rule.price_tolerance_pct))


class MatchingService:
    @staticmethod
    def build_facts(invoice: Invoice) -> list:
        """Translate database rows into the plain data the engine understands."""
        facts = []
        for line in invoice.lines.all():
            po_line = line.po_line
            facts.append(
                LineFacts(
                    line_number=line.line_number,
                    invoiced_qty=line.quantity,
                    invoice_unit_price=line.unit_price,
                    po_unit_price=po_line.unit_price,
                    po_qty=po_line.quantity,
                    received_qty=po_line.received_quantity,
                    previously_invoiced_qty=MatchingQueries.previously_invoiced_qty(po_line.pk, invoice.pk),
                )
            )
        return facts

    @staticmethod
    @transaction.atomic
    def run(invoice: Invoice, *, actor) -> Invoice:
        # Serialize matching per purchase order. Without this lock, two invoices billing the same PO line
        # could be matched at the same instant, both see "nothing billed yet", and both pass (double payment).
        MatchingQueries.lock_purchase_order(invoice.purchase_order_id)
        invoice = InvoiceRepository.get(invoice.pk)  # reload under the lock: status and receipts may have changed
        if invoice.status not in MATCHABLE:
            raise ConflictError(f"An invoice in {invoice.status} status cannot be matched.")

        rule = MatchingRuleRepository.get_active()
        outcome = match_invoice(
            MatchingService.build_facts(invoice), tolerance_from(rule),
            invoice_date=invoice.invoice_date, po_date=invoice.purchase_order.order_date,
        )

        lines_by_number = {l.line_number: l for l in invoice.lines.all()}
        MatchExceptionRepository.replace_open(
            invoice,
            [
                {
                    "invoice_line": lines_by_number.get(d.line_number),
                    "code": d.code, "message": d.message, "expected": d.expected, "actual": d.actual,
                }
                for d in outcome.discrepancies
            ],
        )
        new_status = Invoice.Status.MATCHED if outcome.is_match else Invoice.Status.EXCEPTION
        InvoiceRepository.save(invoice, status=new_status)
        logger.info(
            "Invoice %s matched by user id=%s: %s (%d discrepancies)",
            invoice.invoice_number, actor.pk, new_status, len(outcome.discrepancies),
        )
        record_event(actor, "invoice.matched", "invoice", invoice.pk,
                     f"Invoice {invoice.invoice_number} matched: {new_status}",
                     {"result": new_status, "discrepancies": [d.code for d in outcome.discrepancies]})
        return InvoiceRepository.get(invoice.pk)


class MatchingRuleService:
    @staticmethod
    def update(rule: MatchingRule, *, actor, **fields) -> MatchingRule:
        logger.info("Matching rules changed by admin id=%s: %s", actor.pk, fields)
        record_event(actor, "rules.updated", "matching_rule", rule.pk, "Matching rules changed",
                     {k: str(v) for k, v in fields.items()})
        return MatchingRuleRepository.update(rule, updated_by=actor, **fields)


class ExceptionService:
    @staticmethod
    @transaction.atomic
    def resolve(exception: MatchException, *, actor, note: str) -> MatchException:
        """Accept a discrepancy with a written justification. When none remain open, the invoice is Matched."""
        invoice = exception.invoice
        if exception.status == MatchException.Status.RESOLVED:
            raise ConflictError("This exception has already been resolved.")
        if invoice.status != Invoice.Status.EXCEPTION:
            raise ConflictError(f"Exceptions on an invoice in {invoice.status} status can no longer be resolved.")

        MatchExceptionRepository.save(
            exception, status=MatchException.Status.RESOLVED, resolved_by=actor,
            resolved_at=timezone.now(), resolution_note=note,
        )
        if MatchExceptionRepository.open_count(invoice) == 0:
            InvoiceRepository.save(invoice, status=Invoice.Status.MATCHED)
            logger.info("Invoice %s cleared: all exceptions resolved", invoice.invoice_number)
        logger.info("Exception id=%s (%s) resolved by user id=%s", exception.pk, exception.code, actor.pk)
        record_event(actor, "exception.resolved", "invoice", invoice.pk,
                     f"Exception {exception.code} resolved on invoice {invoice.invoice_number}", {"note": note})
        return MatchExceptionRepository.get(exception.pk)
