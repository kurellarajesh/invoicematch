from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.approvals.repositories import ApprovalRepository
from apps.approvals.serializers import ApprovalSerializer, DecisionSerializer, DeclineSerializer, QueueItemSerializer
from apps.approvals.services import ApprovalService
from apps.core.permissions import roles_required
from apps.invoices.repositories import InvoiceRepository
from apps.invoices.serializers import InvoiceSerializer


def _invoice_or_404(invoice_id):
    invoice = InvoiceRepository.get(invoice_id)
    if invoice is None:
        raise NotFound("Invoice not found.")
    return invoice


class SubmitForApprovalView(APIView):
    permission_classes = [roles_required(Role.ADMIN, Role.AP_CLERK)]

    @extend_schema(request=None, responses=InvoiceSerializer, tags=["approvals"], summary="Send a matched invoice for approval")
    def post(self, request, invoice_id):
        invoice = ApprovalService.submit_for_approval(_invoice_or_404(invoice_id), actor=request.user)
        return Response(InvoiceSerializer(invoice).data)


class ApproveView(APIView):
    permission_classes = [roles_required(Role.APPROVER, Role.ADMIN)]

    @extend_schema(request=DecisionSerializer, responses=InvoiceSerializer, tags=["approvals"], summary="Approve the current level")
    def post(self, request, invoice_id):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = ApprovalService.decide(invoice_id, actor=request.user, approve=True, **serializer.validated_data)
        return Response(InvoiceSerializer(invoice).data)


class DeclineView(APIView):
    permission_classes = [roles_required(Role.APPROVER, Role.ADMIN)]

    @extend_schema(request=DeclineSerializer, responses=InvoiceSerializer, tags=["approvals"], summary="Decline the invoice (reason required)")
    def post(self, request, invoice_id):
        serializer = DeclineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = ApprovalService.decide(invoice_id, actor=request.user, approve=False, **serializer.validated_data)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceApprovalsView(APIView):
    @extend_schema(responses=ApprovalSerializer(many=True), tags=["approvals"], summary="Approval history of an invoice")
    def get(self, request, invoice_id):
        _invoice_or_404(invoice_id)
        return Response(ApprovalSerializer(ApprovalRepository.for_invoice(invoice_id), many=True).data)


class ApprovalQueueView(APIView):
    permission_classes = [roles_required(Role.APPROVER, Role.ADMIN)]

    @extend_schema(responses=QueueItemSerializer(many=True), tags=["approvals"], summary="Invoices waiting for my approval")
    def get(self, request):
        return Response(QueueItemSerializer(ApprovalService.queue_for(request.user), many=True).data)
