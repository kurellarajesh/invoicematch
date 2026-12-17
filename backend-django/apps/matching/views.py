from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.permissions import roles_required
from apps.invoices.repositories import InvoiceRepository
from apps.invoices.serializers import InvoiceSerializer
from apps.matching.models import MatchException
from apps.matching.repositories import MatchingRuleRepository
from apps.matching.serializers import MatchExceptionSerializer, MatchingRuleSerializer
from apps.matching.services import MatchingRuleService, MatchingService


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
