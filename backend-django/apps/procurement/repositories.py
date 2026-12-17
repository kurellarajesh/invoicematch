from typing import Optional

from django.db.models import Q

from apps.procurement.models import GoodsReceipt, GoodsReceiptLine, PurchaseOrder, PurchaseOrderLine, Vendor


class VendorRepository:
    @staticmethod
    def list(*, search: str = "", is_active: Optional[bool] = None):
        qs = Vendor.objects.all()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search) | Q(tax_id__icontains=search))
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return qs

    @staticmethod
    def get(vendor_id: int) -> Optional[Vendor]:
        return Vendor.objects.filter(pk=vendor_id).first()

    @staticmethod
    def code_exists(code: str, *, exclude_id: Optional[int] = None) -> bool:
        qs = Vendor.objects.filter(code__iexact=code)
        if exclude_id:
            qs = qs.exclude(pk=exclude_id)
        return qs.exists()

    @staticmethod
    def create(**fields) -> Vendor:
        return Vendor.objects.create(**fields)

    @staticmethod
    def update(vendor: Vendor, **fields) -> Vendor:
        for name, value in fields.items():
            setattr(vendor, name, value)
        vendor.save()
        return vendor


class PurchaseOrderRepository:
    @staticmethod
    def _base():
        return PurchaseOrder.objects.select_related("vendor").prefetch_related("lines__receipt_lines")

    @staticmethod
    def list(*, status: str = "", vendor_id: Optional[int] = None, search: str = ""):
        qs = PurchaseOrderRepository._base()
        if status:
            qs = qs.filter(status=status)
        if vendor_id:
            qs = qs.filter(vendor_id=vendor_id)
        if search:
            qs = qs.filter(Q(po_number__icontains=search) | Q(vendor__name__icontains=search))
        return qs

    @staticmethod
    def get(po_id: int) -> Optional[PurchaseOrder]:
        return PurchaseOrderRepository._base().filter(pk=po_id).first()

    @staticmethod
    def create(**fields) -> PurchaseOrder:
        return PurchaseOrder.objects.create(**fields)

    @staticmethod
    def set_number(po: PurchaseOrder, number: str) -> None:
        po.po_number = number
        po.save(update_fields=["po_number"])

    @staticmethod
    def replace_lines(po: PurchaseOrder, lines: list) -> None:
        po.lines.all().delete()
        PurchaseOrderLine.objects.bulk_create(
            [PurchaseOrderLine(purchase_order=po, line_number=i, **line) for i, line in enumerate(lines, start=1)]
        )

    @staticmethod
    def save(po: PurchaseOrder, **fields) -> PurchaseOrder:
        for name, value in fields.items():
            setattr(po, name, value)
        po.save()
        return po


class GoodsReceiptRepository:
    @staticmethod
    def _base():
        return GoodsReceipt.objects.select_related("purchase_order", "received_by").prefetch_related("lines")

    @staticmethod
    def list(*, purchase_order_id: Optional[int] = None):
        qs = GoodsReceiptRepository._base()
        if purchase_order_id:
            qs = qs.filter(purchase_order_id=purchase_order_id)
        return qs

    @staticmethod
    def get(receipt_id: int) -> Optional[GoodsReceipt]:
        return GoodsReceiptRepository._base().filter(pk=receipt_id).first()

    @staticmethod
    def lock_purchase_order(po_id: int) -> Optional[PurchaseOrder]:
        """Row-lock the PO so two simultaneous receipts cannot both over-receive."""
        return PurchaseOrder.objects.select_for_update().filter(pk=po_id).first()

    @staticmethod
    def create(**fields) -> GoodsReceipt:
        return GoodsReceipt.objects.create(**fields)

    @staticmethod
    def set_number(receipt: GoodsReceipt, number: str) -> None:
        receipt.receipt_number = number
        receipt.save(update_fields=["receipt_number"])

    @staticmethod
    def add_lines(receipt: GoodsReceipt, lines: list) -> None:
        GoodsReceiptLine.objects.bulk_create([GoodsReceiptLine(goods_receipt=receipt, **line) for line in lines])
