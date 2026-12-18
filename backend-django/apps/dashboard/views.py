from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.serializers import AuditLogSerializer
from apps.dashboard.services import DashboardService


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["dashboard"], summary="Dashboard summary for the signed-in user", responses={200: dict})
    def get(self, request):
        data = DashboardService.summary_for(request.user)
        data["recent_activity"] = AuditLogSerializer(data["recent_activity"], many=True).data
        return Response(data)
