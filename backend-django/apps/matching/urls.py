from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.matching import views

router = DefaultRouter()
router.register("match-exceptions", views.MatchExceptionViewSet, basename="match-exception")

urlpatterns = [
    path("invoices/<int:invoice_id>/match/", views.RunMatchView.as_view(), name="invoice-match"),
    path("matching-rules/", views.MatchingRuleView.as_view(), name="matching-rules"),
]

urlpatterns += router.urls
