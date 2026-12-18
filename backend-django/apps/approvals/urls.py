from django.urls import path

from apps.approvals import views

urlpatterns = [
    path("approvals/queue/", views.ApprovalQueueView.as_view(), name="approval-queue"),
    path("invoices/<int:invoice_id>/submit-for-approval/", views.SubmitForApprovalView.as_view(), name="invoice-submit-approval"),
    path("invoices/<int:invoice_id>/approve/", views.ApproveView.as_view(), name="invoice-approve"),
    path("invoices/<int:invoice_id>/decline/", views.DeclineView.as_view(), name="invoice-decline"),
    path("invoices/<int:invoice_id>/approvals/", views.InvoiceApprovalsView.as_view(), name="invoice-approvals"),
]
