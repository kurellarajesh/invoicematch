from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.permissions import read_any_write_roles, roles_required
from apps.invoices.repositories import InvoiceRepository
from apps.invoices.serializers import InvoiceSerializer
from apps.matching.models import MatchException
from apps.matching.repositories import MatchExceptionRepository, MatchingRuleRepository
from apps.matching.serializers import MatchExceptionSerializer, MatchingRuleSerializer, ResolveExceptionSerializer
from apps.matching.services import ExceptionService, MatchingRuleService, MatchingService


class RunMatchView(APIView):
    permission_classes = [roles_required(Role.ADMIN, Role.AP_CLERK)]

    @extend_schema(request=None, responses=InvoiceSerializer, tags=["matching"], summary="Run three-way matching on an invoice")
    def post(self, request, invoice_id):
        invoice = InvoiceRepository.get(invoice_id)
        if invoice is None:
            raise NotFound("Invoice not found.")
        invoice = MatchingService.run(invoice, actor=request.user)
        exceptions = MatchException.objects.filter(invoice=invoice, status=MatchException.Status.OPEN).select_related("invoice_line")
        return Response(
            {"invoice": InvoiceSerializer(invoice).data, "exceptions": MatchExceptionSerializer(exceptions, many=True).data}
        )


class MatchingRuleView(APIView):
    """Everyone signed in can see the tolerances; only an Admin can change them."""

    def get_permissions(self):
        return [roles_required(Role.ADMIN)()] if self.request.method == "PATCH" else [IsAuthenticated()]

    @extend_schema(responses=MatchingRuleSerializer, tags=["matching"], summary="Get matching tolerances")
    def get(self, request):
        return Response(MatchingRuleSerializer(MatchingRuleRepository.get_active()).data)

    @extend_schema(request=MatchingRuleSerializer, responses=MatchingRuleSerializer, tags=["matching"], summary="Update matching tolerances (admin)")
    def patch(self, request):
        rule = MatchingRuleRepository.get_active()
        serializer = MatchingRuleSerializer(rule, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        rule = MatchingRuleService.update(rule, actor=request.user, **serializer.validated_data)
        return Response(MatchingRuleSerializer(rule).data)


class MatchExceptionViewSet(viewsets.GenericViewSet):
    """The exception queue. Everyone signed in can read; Admin and AP Clerk can resolve."""

    serializer_class = MatchExceptionSerializer
    queryset = MatchException.objects.all()
    permission_classes = [read_any_write_roles(Role.ADMIN, Role.AP_CLERK)]

    def _get(self, pk):
        exception = MatchExceptionRepository.get(pk)
        if exception is None:
            raise NotFound("Exception not found.")
        return exception

    @extend_schema(
        tags=["exceptions"],
        parameters=[OpenApiParameter("status", str), OpenApiParameter("code", str), OpenApiParameter("invoice", int)],
        summary="List matching exceptions",
    )
    def list(self, request):
        q = request.query_params
        invoice = q.get("invoice")
        qs = MatchExceptionRepository.list(
            status=q.get("status", ""), code=q.get("code", ""), invoice_id=int(invoice) if invoice and invoice.isdigit() else None
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(tags=["exceptions"], summary="Get an exception")
    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self._get(pk)).data)

    @extend_schema(tags=["exceptions"], request=ResolveExceptionSerializer, summary="Resolve an exception with a note")
    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        serializer = ResolveExceptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        exception = ExceptionService.resolve(self._get(pk), actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(exception).data)
