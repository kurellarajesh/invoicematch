from decimal import Decimal

from rest_framework import serializers

from apps.procurement.models import GoodsReceipt, GoodsReceiptLine, PurchaseOrder, PurchaseOrderLine, Vendor


class VendorSerializer(serializers.ModelSerializer):
    code = serializers.RegexField(r"^[A-Za-z0-9-]{2,20}$", error_messages={"invalid": "Use 2-20 letters, digits or hyphens."})

    class Meta:
        model = Vendor
        fields = [
            "id", "name", "code", "email", "phone", "tax_id", "address",
            "payment_terms_days", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    received_quantity = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)

    class Meta:
        model = PurchaseOrderLine
        fields = ["id", "line_number", "description", "unit", "quantity", "unit_price", "line_total", "received_quantity"]
        read_only_fields = ["id", "line_number", "line_total", "received_quantity"]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    vendor = serializers.PrimaryKeyRelatedField(queryset=Vendor.objects.all())
    vendor_name = serializers.CharField(source="vendor.name", read_only=True)
    lines = PurchaseOrderLineSerializer(many=True, allow_empty=False)
    total_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id", "po_number", "vendor", "vendor_name", "status", "order_date", "expected_date",
            "currency", "notes", "lines", "total_amount", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "po_number", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        order_date, expected = attrs.get("order_date"), attrs.get("expected_date")
        if order_date and expected and expected < order_date:
            raise serializers.ValidationError({"expected_date": "Expected date cannot be before the order date."})
        return attrs


class GoodsReceiptLineSerializer(serializers.ModelSerializer):
    po_line = serializers.PrimaryKeyRelatedField(queryset=PurchaseOrderLine.objects.all())
    quantity_received = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))

    class Meta:
        model = GoodsReceiptLine
        fields = ["id", "po_line", "quantity_received"]
        read_only_fields = ["id"]


class GoodsReceiptSerializer(serializers.ModelSerializer):
    purchase_order = serializers.PrimaryKeyRelatedField(queryset=PurchaseOrder.objects.all())
    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    lines = GoodsReceiptLineSerializer(many=True, allow_empty=False)

    class Meta:
        model = GoodsReceipt
        fields = ["id", "receipt_number", "purchase_order", "po_number", "received_date", "notes", "lines", "created_at"]
        read_only_fields = ["id", "receipt_number", "created_at"]
