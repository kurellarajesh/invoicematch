from decimal import Decimal
from typing import Optional

from django.db.models import Sum

from apps.invoices.models import Invoice, InvoiceLine
from apps.matching.models import MatchException, MatchingRule


class MatchingRuleRepository:
    @staticmethod
    def get_active() -> MatchingRule:
        rule = MatchingRule.objects.order_by("id").first()
        return rule or MatchingRule.objects.create()

    @staticmethod
    def update(rule: MatchingRule, **fields) -> MatchingRule:
        for name, value in fields.items():
            setattr(rule, name, value)
        rule.save()
        return rule


class MatchingQueries:
    @staticmethod
    def previously_invoiced_qty(po_line_id: int, exclude_invoice_id: int) -> Decimal:
        """Quantity already billed on this PO line by other invoices that were not rejected."""
        total = (
            InvoiceLine.objects.filter(po_line_id=po_line_id)
            .exclude(invoice_id=exclude_invoice_id)
            .exclude(invoice__status=Invoice.Status.REJECTED)
            .aggregate(total=Sum("quantity"))["total"]
        )
        return total or Decimal("0")


class MatchExceptionRepository:
    @staticmethod
    def replace_open(invoice: Invoice, rows: list) -> list:
        """A re-run replaces still-open exceptions; resolved ones stay as history."""
        MatchException.objects.filter(invoice=invoice, status=MatchException.Status.OPEN).delete()
        return MatchException.objects.bulk_create([MatchException(invoice=invoice, **row) for row in rows])


    @staticmethod
    def list(*, status: str = "", code: str = "", invoice_id: Optional[int] = None):
        qs = MatchException.objects.select_related("invoice_line", "invoice")
        if status:
            qs = qs.filter(status=status)
        if code:
            qs = qs.filter(code=code)
        if invoice_id:
            qs = qs.filter(invoice_id=invoice_id)
        return qs

    @staticmethod
    def get(exception_id: int) -> Optional[MatchException]:
        return MatchException.objects.select_related("invoice_line", "invoice").filter(pk=exception_id).first()

    @staticmethod
    def open_count(invoice: Invoice) -> int:
        return MatchException.objects.filter(invoice=invoice, status=MatchException.Status.OPEN).count()

    @staticmethod
    def save(exception: MatchException, **fields) -> MatchException:
        for name, value in fields.items():
            setattr(exception, name, value)
        exception.save()
        return exception
