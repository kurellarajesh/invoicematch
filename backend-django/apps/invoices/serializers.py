from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.invoices.models import Invoice, InvoiceLine
from apps.procurement.models import PurchaseOrder, PurchaseOrderLine


class InvoiceLineSerializer(serializers.ModelSerializer):
    po_line = serializers.PrimaryKeyRelatedField(queryset=PurchaseOrderLine.objects.all())
    description = serializers.CharField(max_length=255, required=False, allow_blank=True)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceLine
        fields = ["id", "line_number", "po_line", "description", "quantity", "unit_price", "line_total"]
        read_only_fields = ["id", "line_number", "line_total"]


class InvoiceSerializer(serializers.ModelSerializer):
    purchase_order = serializers.PrimaryKeyRelatedField(queryset=PurchaseOrder.objects.select_related("vendor"))
    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    vendor_name = serializers.CharField(source="vendor.name", read_only=True)
    invoice_number = serializers.CharField(max_length=50)
    due_date = serializers.DateField(required=False, allow_null=True)
    tax_amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0"), required=False)
    lines = InvoiceLineSerializer(many=True, allow_empty=False)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "purchase_order", "po_number", "vendor", "vendor_name", "status",
            "invoice_date", "due_date", "currency", "tax_amount", "notes", "rejection_reason", "lines", "subtotal", "total_amount",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "vendor", "status", "rejection_reason", "created_at", "updated_at"]

    def validate_invoice_number(self, value):
        return value.strip().upper()

    def validate_invoice_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Invoice date cannot be in the future.")
        return value

    def validate(self, attrs):
        if attrs.get("due_date") and attrs["due_date"] < attrs["invoice_date"]:
            raise serializers.ValidationError({"due_date": "Due date cannot be before the invoice date."})
        po_line_ids = [item["po_line"].pk for item in attrs["lines"]]
        if len(po_line_ids) != len(set(po_line_ids)):
            raise serializers.ValidationError({"lines": "A purchase order line can appear only once per invoice."})
        return attrs


class RejectInvoiceSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000)
