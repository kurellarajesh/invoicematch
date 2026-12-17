import logging
from decimal import Decimal

from django.db import transaction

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
        return InvoiceRepository.get(invoice.pk)


class MatchingRuleService:
    @staticmethod
    def update(rule: MatchingRule, *, actor, **fields) -> MatchingRule:
        logger.info("Matching rules changed by admin id=%s: %s", actor.pk, fields)
        return MatchingRuleRepository.update(rule, updated_by=actor, **fields)
