"""Creates a small, realistic demo data set so a fresh install is not an empty screen.

    python manage.py seed_demo

It goes through the same service layer as the API, so the data obeys every business rule.
Safe to run twice: it does nothing if the demo users already exist.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.approvals.services import ApprovalService
from apps.invoices.services import InvoiceService
from apps.matching.services import MatchingService
from apps.procurement.models import PurchaseOrderLine
from apps.procurement.services import GoodsReceiptService, PurchaseOrderService, VendorService

DEMO_PASSWORD = "Demo-Pass#2026"
DEMO_USERS = [
    ("admin@demo.local", "Asha", "Admin", Role.ADMIN),
    ("clerk@demo.local", "Chetan", "Clerk", Role.AP_CLERK),
    ("approver@demo.local", "Anil", "Approver", Role.APPROVER),
    ("viewer@demo.local", "Veena", "Viewer", Role.VIEWER),
]


class Command(BaseCommand):
    help = "Create demo users, vendors, purchase orders, receipts and invoices."

    def handle(self, *args, **options):
        if User.objects.filter(email="admin@demo.local").exists():
            self.stdout.write("Demo data already exists; nothing to do.")
            return

        users = {
            role: User.objects.create_user(email, DEMO_PASSWORD, first_name=first, last_name=last, role=role)
            for email, first, last, role in DEMO_USERS
        }
        clerk = users[Role.AP_CLERK]
        today = timezone.localdate()

        steel = VendorService.create(actor=clerk, name="Sri Steel Traders", code="SRISTEEL", email="accounts@sristeel.example",
                                     tax_id="36ABCDE1234F1Z5", payment_terms_days=30)
        cement = VendorService.create(actor=clerk, name="Deccan Cement Co", code="DECCAN", email="billing@deccan.example",
                                      payment_terms_days=45)

        po1 = self._po(clerk, steel, [("TMT bars 12mm", "KG", "2000", "62.50"), ("Binding wire", "KG", "150", "78.00")])
        self._receive(clerk, po1, ["1", "1"])  # everything arrived
        po2 = self._po(clerk, cement, [("OPC 53 cement", "BAG", "500", "385.00")])
        self._receive(clerk, po2, ["0.6"])  # 60% arrived
        self._po(clerk, cement, [("Fly ash bricks", "EA", "10000", "7.20")], issue=False)  # left as a draft

        # 1) A clean invoice, matched and waiting for approval.
        inv1 = self._invoice(clerk, po1, "SS-2026-001", today, {1: ("2000", "62.50"), 2: ("150", "78.00")})
        MatchingService.run(inv1, actor=clerk)
        ApprovalService.submit_for_approval(inv1.__class__.objects.get(pk=inv1.pk), actor=clerk)

        # 2) An invoice with a price increase and over-billing: lands in the exception queue.
        inv2 = self._invoice(clerk, po2, "DC-7781", today, {1: ("500", "410.00")})
        MatchingService.run(inv2, actor=clerk)

        # 3) A freshly submitted invoice that has not been matched yet.
        self._invoice(clerk, po1, "SS-2026-002", today, {1: ("10", "62.50")})

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"Sign in with any of: {', '.join(e for e, *_ in DEMO_USERS)}  |  password: {DEMO_PASSWORD}")

    def _po(self, actor, vendor, lines, issue=True):
        po = PurchaseOrderService.create(
            actor=actor, vendor=vendor,
            lines=[{"description": d, "unit": u, "quantity": q, "unit_price": p} for d, u, q, p in lines],
        )
        return PurchaseOrderService.issue(po, actor) if issue else po

    def _receive(self, actor, po, fractions):
        """Record a receipt for a fraction of each line's ordered quantity (exact decimal arithmetic)."""
        lines = [
            {"po_line": line, "quantity_received": (line.quantity * Decimal(fraction)).quantize(Decimal("0.001"))}
            for line, fraction in zip(po.lines.all(), fractions)
        ]
        GoodsReceiptService.create(actor=actor, purchase_order=po, lines=lines)

    def _invoice(self, actor, po, number, date, by_line_number):
        po = type(po).objects.get(pk=po.pk)
        lines = []
        for line in PurchaseOrderLine.objects.filter(purchase_order=po):
            if line.line_number in by_line_number:
                qty, price = by_line_number[line.line_number]
                lines.append({"po_line": line, "quantity": qty, "unit_price": price})
        return InvoiceService.submit(actor=actor, purchase_order=po, lines=lines, invoice_number=number, invoice_date=date)
