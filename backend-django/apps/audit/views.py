from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.core.permissions import roles_required


class AuditLogViewSet(viewsets.GenericViewSet):
    """Administrators can search the full audit trail."""

    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.all()
    permission_classes = [roles_required(Role.ADMIN)]

    @extend_schema(
        tags=["audit"],
        parameters=[OpenApiParameter(n, str) for n in ("action", "entity_type", "entity_id", "actor")],
        summary="Search the audit log (admin)",
    )
    def list(self, request):
        q = request.query_params
        qs = AuditLog.objects.all()
        if q.get("action"):
            qs = qs.filter(action=q["action"])
        if q.get("entity_type"):
            qs = qs.filter(entity_type=q["entity_type"])
        if q.get("entity_id", "").isdigit():
            qs = qs.filter(entity_id=int(q["entity_id"]))
        if q.get("actor", "").isdigit():
            qs = qs.filter(actor_id=int(q["actor"]))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class InvoiceHistoryView(APIView):
    """Timeline for a single invoice, visible to everyone signed in."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=AuditLogSerializer(many=True), tags=["audit"], summary="History of one invoice")
    def get(self, request, invoice_id):
        qs = AuditLog.objects.filter(entity_type="invoice", entity_id=invoice_id).order_by("created_at", "id")
        return Response(AuditLogSerializer(qs, many=True).data)
