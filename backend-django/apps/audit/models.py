from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Append-only record of significant actions. Rows are never updated or deleted by the app."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    actor_email = models.CharField(max_length=254, blank=True)  # kept even if the user is later removed
    action = models.CharField(max_length=50, db_index=True)
    entity_type = models.CharField(max_length=30, db_index=True)
    entity_id = models.PositiveBigIntegerField(null=True, blank=True)
    summary = models.CharField(max_length=500)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["entity_type", "entity_id"])]
