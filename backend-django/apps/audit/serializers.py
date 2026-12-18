from rest_framework import serializers

from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "actor", "actor_email", "action", "entity_type", "entity_id", "summary", "metadata", "created_at"]
        read_only_fields = fields
