from rest_framework.routers import DefaultRouter

from apps.procurement import views

router = DefaultRouter()
router.register("vendors", views.VendorViewSet, basename="vendor")

urlpatterns = router.urls
