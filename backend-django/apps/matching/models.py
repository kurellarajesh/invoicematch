from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.invoices.models import Invoice, InvoiceLine


class MatchingRule(models.Model):
    """Tolerances used by the matching engine. A single active row is edited by administrators."""

    quantity_tolerance_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("2.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    price_tolerance_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    second_approval_threshold = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("50000.00"),
        help_text="Invoices with a total above this amount need a second, administrator-level approval.",
        validators=[MinValueValidator(Decimal("0"))],
    )
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)


class MatchException(models.Model):
    """One discrepancy found while matching an invoice. These form the exception queue."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="exceptions")
    invoice_line = models.ForeignKey(InvoiceLine, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    code = models.CharField(max_length=30, db_index=True)
    message = models.CharField(max_length=500)
    expected = models.CharField(max_length=50, blank=True)
    actual = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Newest invoices first; within one invoice, in the order the discrepancies were found (line 1 first).
        ordering = ["-invoice_id", "id"]
