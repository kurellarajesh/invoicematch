from rest_framework import serializers

from apps.matching.models import MatchException, MatchingRule


class MatchExceptionSerializer(serializers.ModelSerializer):
    line_number = serializers.IntegerField(source="invoice_line.line_number", read_only=True, default=None)

    class Meta:
        model = MatchException
        fields = [
            "id", "invoice", "line_number", "code", "message", "expected", "actual",
            "status", "resolved_by", "resolved_at", "resolution_note", "created_at",
        ]
        read_only_fields = fields


class MatchingRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = MatchingRule
        fields = ["quantity_tolerance_pct", "price_tolerance_pct", "second_approval_threshold", "updated_at"]
        read_only_fields = ["updated_at"]


class ResolveExceptionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=1000)
