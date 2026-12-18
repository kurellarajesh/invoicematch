import logging

from django.db import transaction

from apps.audit.services import record_event
from apps.core.exceptions import ConflictError
from rest_framework.exceptions import NotFound, ValidationError

from apps.procurement.models import GoodsReceipt, PurchaseOrder, Vendor
from apps.procurement.repositories import GoodsReceiptRepository, PurchaseOrderRepository, VendorRepository

logger = logging.getLogger(__name__)


class VendorService:
    @staticmethod
    def create(*, actor, **data) -> Vendor:
        data["code"] = data["code"].upper()
        if VendorRepository.code_exists(data["code"]):
            raise ConflictError(f"A vendor with code {data['code']} already exists.")
        vendor = VendorRepository.create(created_by=actor, **data)
        logger.info("Vendor %s created by user id=%s", vendor.code, actor.pk)
        record_event(actor, "vendor.created", "vendor", vendor.pk, f"Vendor {vendor.code} created", {"name": vendor.name})
        return vendor

    @staticmethod
    def update(vendor: Vendor, **data) -> Vendor:
        if "code" in data:
            data["code"] = data["code"].upper()
            if VendorRepository.code_exists(data["code"], exclude_id=vendor.pk):
                raise ConflictError(f"A vendor with code {data['code']} already exists.")
        return VendorRepository.update(vendor, **data)

    @staticmethod
    def deactivate(vendor: Vendor) -> Vendor:
        """Vendors are never hard-deleted: invoices and purchase orders keep referencing them."""
        return VendorRepository.update(vendor, is_active=False)


Status = PurchaseOrder.Status

# Allowed state transitions for a purchase order.
PO_TRANSITIONS = {
    Status.DRAFT: {Status.ISSUED, Status.CANCELLED},
    Status.ISSUED: {Status.PARTIALLY_RECEIVED, Status.FULLY_RECEIVED, Status.CANCELLED},
    Status.PARTIALLY_RECEIVED: {Status.FULLY_RECEIVED},
    Status.FULLY_RECEIVED: set(),
    Status.CANCELLED: set(),
}


class PurchaseOrderService:
    @staticmethod
    def _ensure_vendor_active(vendor: Vendor) -> None:
        if not vendor.is_active:
            raise ConflictError("Cannot raise a purchase order for an inactive vendor.")

    @staticmethod
    @transaction.atomic
    def create(*, actor, lines: list, vendor: Vendor, **data) -> PurchaseOrder:
        PurchaseOrderService._ensure_vendor_active(vendor)
        po = PurchaseOrderRepository.create(vendor=vendor, created_by=actor, **data)
        # The id is unique and race-free, so it makes a safe human-readable number.
        PurchaseOrderRepository.set_number(po, f"PO-{po.order_date.year}-{po.pk:05d}")
        PurchaseOrderRepository.replace_lines(po, lines)
        logger.info("Purchase order %s created by user id=%s", po.po_number, actor.pk)
        record_event(actor, "po.created", "purchase_order", po.pk, f"Purchase order {po.po_number} created", {"vendor": vendor.name})
        return PurchaseOrderRepository.get(po.pk)

    @staticmethod
    @transaction.atomic
    def update(po: PurchaseOrder, *, lines=None, **data) -> PurchaseOrder:
        if po.status != Status.DRAFT:
            raise ConflictError("Only draft purchase orders can be edited.")
        if "vendor" in data:
            PurchaseOrderService._ensure_vendor_active(data["vendor"])
        PurchaseOrderRepository.save(po, **data)
        if lines is not None:
            PurchaseOrderRepository.replace_lines(po, lines)
        return PurchaseOrderRepository.get(po.pk)

    @staticmethod
    def transition(po: PurchaseOrder, new_status: str, actor=None) -> PurchaseOrder:
        if new_status not in PO_TRANSITIONS[po.status]:
            raise ConflictError(f"Cannot move a purchase order from {po.status} to {new_status}.")
        if new_status == Status.ISSUED and not po.lines.exists():
            raise ConflictError("A purchase order needs at least one line before it can be issued.")
        PurchaseOrderRepository.save(po, status=new_status)
        logger.info("Purchase order %s -> %s", po.po_number, new_status)
        record_event(actor, f"po.{new_status.lower()}", "purchase_order", po.pk, f"Purchase order {po.po_number} -> {new_status}")
        return PurchaseOrderRepository.get(po.pk)

    @staticmethod
    def issue(po: PurchaseOrder, actor=None) -> PurchaseOrder:
        return PurchaseOrderService.transition(po, Status.ISSUED, actor)

    @staticmethod
    def cancel(po: PurchaseOrder, actor=None) -> PurchaseOrder:
        return PurchaseOrderService.transition(po, Status.CANCELLED, actor)


class GoodsReceiptService:
    RECEIVABLE = (Status.ISSUED, Status.PARTIALLY_RECEIVED)

    @staticmethod
    @transaction.atomic
    def create(*, actor, purchase_order: PurchaseOrder, lines: list, **data) -> GoodsReceipt:
        po = GoodsReceiptRepository.lock_purchase_order(purchase_order.pk)
        if po is None:
            raise NotFound("Purchase order not found.")
        if po.status not in GoodsReceiptService.RECEIVABLE:
            raise ConflictError(f"Goods cannot be received against a {po.status} purchase order.")

        po = PurchaseOrderRepository.get(po.pk)  # reload with prefetched lines and receipts
        po_lines = {line.pk: line for line in po.lines.all()}
        seen = set()
        for item in lines:
            line = po_lines.get(item["po_line"].pk)
            if line is None:
                raise ValidationError({"lines": [f"Line {item['po_line'].pk} does not belong to {po.po_number}."]})
            if line.pk in seen:
                raise ValidationError({"lines": [f"Line {line.line_number} appears more than once."]})
            seen.add(line.pk)
            if item["quantity_received"] > line.remaining_quantity:
                raise ConflictError(
                    f"Line {line.line_number}: only {line.remaining_quantity} remaining to receive, "
                    f"but {item['quantity_received']} was entered."
                )

        receipt = GoodsReceiptRepository.create(purchase_order=po, received_by=actor, **data)
        GoodsReceiptRepository.set_number(receipt, f"GR-{receipt.received_date.year}-{receipt.pk:05d}")
        GoodsReceiptRepository.add_lines(
            receipt, [{"po_line_id": i["po_line"].pk, "quantity_received": i["quantity_received"]} for i in lines]
        )

        po = PurchaseOrderRepository.get(po.pk)
        fully = all(line.remaining_quantity <= 0 for line in po.lines.all())
        PurchaseOrderRepository.save(po, status=Status.FULLY_RECEIVED if fully else Status.PARTIALLY_RECEIVED)
        logger.info("Goods receipt %s recorded for %s by user id=%s", receipt.receipt_number, po.po_number, actor.pk)
        record_event(actor, "receipt.created", "purchase_order", po.pk, f"Goods receipt {receipt.receipt_number} recorded for {po.po_number}")
        return GoodsReceiptRepository.get(receipt.pk)
