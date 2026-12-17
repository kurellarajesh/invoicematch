import logging

from django.db import transaction

from apps.core.exceptions import ConflictError
from apps.procurement.models import PurchaseOrder, Vendor
from apps.procurement.repositories import PurchaseOrderRepository, VendorRepository

logger = logging.getLogger(__name__)


class VendorService:
    @staticmethod
    def create(*, actor, **data) -> Vendor:
        data["code"] = data["code"].upper()
        if VendorRepository.code_exists(data["code"]):
            raise ConflictError(f"A vendor with code {data['code']} already exists.")
        vendor = VendorRepository.create(created_by=actor, **data)
        logger.info("Vendor %s created by user id=%s", vendor.code, actor.pk)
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
    def transition(po: PurchaseOrder, new_status: str) -> PurchaseOrder:
        if new_status not in PO_TRANSITIONS[po.status]:
            raise ConflictError(f"Cannot move a purchase order from {po.status} to {new_status}.")
        if new_status == Status.ISSUED and not po.lines.exists():
            raise ConflictError("A purchase order needs at least one line before it can be issued.")
        PurchaseOrderRepository.save(po, status=new_status)
        logger.info("Purchase order %s -> %s", po.po_number, new_status)
        return PurchaseOrderRepository.get(po.pk)

    @staticmethod
    def issue(po: PurchaseOrder) -> PurchaseOrder:
        return PurchaseOrderService.transition(po, Status.ISSUED)

    @staticmethod
    def cancel(po: PurchaseOrder) -> PurchaseOrder:
        return PurchaseOrderService.transition(po, Status.CANCELLED)
