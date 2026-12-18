from rest_framework import serializers

from apps.approvals.models import InvoiceApproval


class ApprovalSerializer(serializers.ModelSerializer):
    approver_email = serializers.CharField(source="approver.email", read_only=True, default=None)

    class Meta:
        model = InvoiceApproval
        fields = ["id", "invoice", "level", "decision", "approver", "approver_email", "comment", "decided_at"]
        read_only_fields = fields


class QueueItemSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    vendor_name = serializers.CharField(source="invoice.vendor.name", read_only=True)
    total_amount = serializers.DecimalField(source="invoice.total_amount", max_digits=14, decimal_places=2, read_only=True)
    invoice_date = serializers.DateField(source="invoice.invoice_date", read_only=True)

    class Meta:
        model = InvoiceApproval
        fields = ["id", "invoice", "invoice_number", "vendor_name", "total_amount", "invoice_date", "level"]
        read_only_fields = fields


class DecisionSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class DeclineSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=1000)  # a reason is mandatory when declining
