from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts import views as account_views
from apps.core.views import HealthView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", HealthView.as_view(), name="health"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/users/", account_views.UserListView.as_view(), name="user-list"),
    path("api/v1/users/<int:user_id>/role/", account_views.UserRoleView.as_view(), name="user-role"),
    path("api/v1/", include("apps.procurement.urls")),
    path("api/v1/", include("apps.invoices.urls")),
    path("api/v1/", include("apps.matching.urls")),
    path("api/v1/", include("apps.approvals.urls")),
    path("api/v1/", include("apps.audit.urls")),
    path("api/v1/", include("apps.dashboard.urls")),
    path("api/v1/", include("apps.chatbot.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
