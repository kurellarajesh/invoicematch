from django.conf import settings
from django.db import models

from apps.invoices.models import Invoice


class InvoiceApproval(models.Model):
    """One required approval step for an invoice. High-value invoices need two levels."""

    class Decision(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        DECLINED = "DECLINED", "Declined"
        CANCELLED = "CANCELLED", "Cancelled"  # a lower level declined, so this step is no longer needed

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="approvals")
    level = models.PositiveSmallIntegerField()
    decision = models.CharField(max_length=10, choices=Decision.choices, default=Decision.PENDING, db_index=True)
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    comment = models.TextField(blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["invoice_id", "level"]
        constraints = [models.UniqueConstraint(fields=["invoice", "level"], name="uniq_invoice_approval_level")]
