"""Read-only aggregate queries used by the dashboard."""
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum

from apps.audit.models import AuditLog
from apps.invoices.models import Invoice, InvoiceLine
from apps.matching.models import MatchException
from apps.procurement.models import PurchaseOrder, Vendor

TWO = Decimal("0.01")
LINE_VALUE = ExpressionWrapper(F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=20, decimal_places=4))


class DashboardRepository:
    @staticmethod
    def invoice_counts() -> dict:
        return dict(Invoice.objects.values_list("status").annotate(n=Count("id")))

    @staticmethod
    def invoice_amounts() -> dict:
        """Invoice value per status: sum of line values plus tax."""
        totals = {}
        for status, value in InvoiceLine.objects.values_list("invoice__status").annotate(v=Sum(LINE_VALUE)):
            totals[status] = totals.get(status, Decimal("0")) + (value or Decimal("0"))
        for status, tax in Invoice.objects.values_list("status").annotate(t=Sum("tax_amount")):
            totals[status] = totals.get(status, Decimal("0")) + (tax or Decimal("0"))
        return {k: v.quantize(TWO) for k, v in totals.items()}

    @staticmethod
    def open_exception_counts() -> dict:
        return dict(MatchException.objects.filter(status=MatchException.Status.OPEN).values_list("code").annotate(n=Count("id")))

    @staticmethod
    def po_counts() -> dict:
        return dict(PurchaseOrder.objects.values_list("status").annotate(n=Count("id")))

    @staticmethod
    def active_vendor_count() -> int:
        return Vendor.objects.filter(is_active=True).count()

    @staticmethod
    def top_vendors_by_approved_value(limit: int = 5) -> list:
        rows = (
            InvoiceLine.objects.filter(invoice__status=Invoice.Status.APPROVED)
            .values("invoice__vendor__name")
            .annotate(v=Sum(LINE_VALUE))
            .order_by("-v")[:limit]
        )
        return [{"vendor": r["invoice__vendor__name"], "amount": r["v"].quantize(TWO)} for r in rows]

    @staticmethod
    def recent_activity(limit: int = 10):
        return AuditLog.objects.all()[:limit]
