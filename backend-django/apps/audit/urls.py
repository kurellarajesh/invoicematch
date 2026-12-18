from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.audit import views

router = DefaultRouter()
router.register("audit-logs", views.AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("invoices/<int:invoice_id>/history/", views.InvoiceHistoryView.as_view(), name="invoice-history"),
] + router.urls
