from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.core.permissions import read_any_write_roles
from apps.invoices.models import Invoice
from apps.invoices.repositories import InvoiceRepository
from apps.invoices.serializers import InvoiceSerializer, RejectInvoiceSerializer
from apps.invoices.services import InvoiceRejectService, InvoiceService


def _int(value):
    return int(value) if value and value.isdigit() else None


class InvoiceViewSet(viewsets.GenericViewSet):
    """Vendor invoices. Everyone signed in can read; Admin and AP Clerk can submit."""

    serializer_class = InvoiceSerializer
    queryset = Invoice.objects.all()
    permission_classes = [read_any_write_roles(Role.ADMIN, Role.AP_CLERK)]

    def _get_invoice(self, pk):
        invoice = InvoiceRepository.get(pk)
        if invoice is None:
            raise NotFound("Invoice not found.")
        return invoice

    @extend_schema(
        tags=["invoices"],
        parameters=[
            OpenApiParameter("status", str), OpenApiParameter("vendor", int),
            OpenApiParameter("purchase_order", int), OpenApiParameter("search", str),
        ],
        summary="List invoices",
    )
    def list(self, request):
        q = request.query_params
        qs = InvoiceRepository.list(
            status=q.get("status", ""), vendor_id=_int(q.get("vendor")),
            po_id=_int(q.get("purchase_order")), search=q.get("search", ""),
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(tags=["invoices"], summary="Submit an invoice")
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = InvoiceService.submit(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(invoice).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["invoices"], summary="Get an invoice")
    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self._get_invoice(pk)).data)

    @extend_schema(tags=["invoices"], request=RejectInvoiceSerializer, summary="Reject an invoice with a reason")
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = RejectInvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = InvoiceRejectService.reject(self._get_invoice(pk), actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(invoice).data)
