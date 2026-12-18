from django.urls import path

from apps.dashboard import views

urlpatterns = [path("dashboard/", views.DashboardView.as_view(), name="dashboard")]
