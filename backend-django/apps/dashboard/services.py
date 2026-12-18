from decimal import Decimal

from apps.approvals.services import ApprovalService
from apps.dashboard.repositories import DashboardRepository
from apps.invoices.models import Invoice
from apps.procurement.models import PurchaseOrder


def money(value: Decimal) -> str:
    """Money is sent as an exact string, never a float."""
    return f"{value:.2f}"


def _zero_filled(choices, counts: dict) -> dict:
    return {value: counts.get(value, 0) for value, _ in choices}


class DashboardService:
    @staticmethod
    def summary_for(user) -> dict:
        counts = DashboardRepository.invoice_counts()
        amounts = DashboardRepository.invoice_amounts()
        exception_counts = DashboardRepository.open_exception_counts()
        return {
            "invoices": {
                "total": sum(counts.values()),
                "by_status": _zero_filled(Invoice.Status.choices, counts),
                "amount_by_status": {value: money(amounts.get(value, Decimal("0"))) for value, _ in Invoice.Status.choices},
            },
            "exceptions": {"open": sum(exception_counts.values()), "by_code": exception_counts},
            "purchase_orders": {"by_status": _zero_filled(PurchaseOrder.Status.choices, DashboardRepository.po_counts())},
            "vendors": {"active": DashboardRepository.active_vendor_count()},
            "approvals": {"awaiting_me": len(ApprovalService.queue_for(user))},
            "top_vendors": [
                {"vendor": row["vendor"], "amount": money(row["amount"])}
                for row in DashboardRepository.top_vendors_by_approved_value()
            ],
            "recent_activity": list(DashboardRepository.recent_activity()),
        }
