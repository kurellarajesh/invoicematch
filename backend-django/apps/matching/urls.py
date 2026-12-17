from django.urls import path

from apps.matching import views

urlpatterns = [
    path("invoices/<int:invoice_id>/match/", views.RunMatchView.as_view(), name="invoice-match"),
    path("matching-rules/", views.MatchingRuleView.as_view(), name="matching-rules"),
]
