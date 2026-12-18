from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.core.permissions import read_any_write_roles
from apps.procurement.models import Vendor
from apps.procurement.models import PurchaseOrder
from apps.procurement.models import GoodsReceipt
from apps.procurement.repositories import GoodsReceiptRepository, PurchaseOrderRepository, VendorRepository
from apps.procurement.serializers import GoodsReceiptSerializer, PurchaseOrderSerializer, VendorSerializer
from apps.procurement.services import GoodsReceiptService, PurchaseOrderService, VendorService

WRITE_ROLES = (Role.ADMIN, Role.AP_CLERK)


class VendorViewSet(viewsets.GenericViewSet):
    """Vendors. Everyone signed in can read; Admin and AP Clerk can modify."""

    serializer_class = VendorSerializer
    queryset = Vendor.objects.all()
    permission_classes = [read_any_write_roles(*WRITE_ROLES)]

    def _get_vendor(self, pk):
        return get_object_or_404(Vendor, pk=pk)

    @extend_schema(
        tags=["vendors"],
        parameters=[OpenApiParameter("search", str), OpenApiParameter("is_active", bool)],
        summary="List vendors",
    )
    def list(self, request):
        raw = request.query_params.get("is_active")
        is_active = None if raw is None else raw.lower() == "true"
        qs = VendorRepository.list(search=request.query_params.get("search", ""), is_active=is_active)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(tags=["vendors"], summary="Create a vendor")
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vendor = VendorService.create(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(vendor).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["vendors"], summary="Get a vendor")
    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self._get_vendor(pk)).data)

    @extend_schema(tags=["vendors"], summary="Update a vendor")
    def partial_update(self, request, pk=None):
        vendor = self._get_vendor(pk)
        serializer = self.get_serializer(vendor, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(self.get_serializer(VendorService.update(vendor, **serializer.validated_data)).data)

    @extend_schema(tags=["vendors"], summary="Deactivate a vendor (soft delete)", responses={204: None})
    def destroy(self, request, pk=None):
        VendorService.deactivate(self._get_vendor(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PurchaseOrderViewSet(viewsets.GenericViewSet):
    """Purchase orders. Everyone signed in can read; Admin and AP Clerk can modify."""

    serializer_class = PurchaseOrderSerializer
    queryset = PurchaseOrder.objects.all()
    permission_classes = [read_any_write_roles(*WRITE_ROLES)]

    def _get_po(self, pk):
        po = PurchaseOrderRepository.get(pk)
        if po is None:
            raise NotFound("Purchase order not found.")
        return po

    @extend_schema(
        tags=["purchase-orders"],
        parameters=[OpenApiParameter("status", str), OpenApiParameter("vendor", int), OpenApiParameter("search", str)],
        summary="List purchase orders",
    )
    def list(self, request):
        vendor = request.query_params.get("vendor")
        qs = PurchaseOrderRepository.list(
            status=request.query_params.get("status", ""),
            vendor_id=int(vendor) if vendor and vendor.isdigit() else None,
            search=request.query_params.get("search", ""),
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(tags=["purchase-orders"], summary="Create a purchase order")
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        po = PurchaseOrderService.create(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(po).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["purchase-orders"], summary="Get a purchase order")
    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self._get_po(pk)).data)

    @extend_schema(tags=["purchase-orders"], summary="Edit a draft purchase order")
    def partial_update(self, request, pk=None):
        po = self._get_po(pk)
        serializer = self.get_serializer(po, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(self.get_serializer(PurchaseOrderService.update(po, **serializer.validated_data)).data)

    @extend_schema(tags=["purchase-orders"], summary="Issue a draft purchase order", request=None)
    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        return Response(self.get_serializer(PurchaseOrderService.issue(self._get_po(pk), request.user)).data)

    @extend_schema(tags=["purchase-orders"], summary="Cancel a purchase order", request=None)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return Response(self.get_serializer(PurchaseOrderService.cancel(self._get_po(pk), request.user)).data)


class GoodsReceiptViewSet(viewsets.GenericViewSet):
    """Goods receipts are immutable once recorded: create and read only."""

    serializer_class = GoodsReceiptSerializer
    queryset = GoodsReceipt.objects.all()
    permission_classes = [read_any_write_roles(*WRITE_ROLES)]

    @extend_schema(tags=["goods-receipts"], parameters=[OpenApiParameter("purchase_order", int)], summary="List goods receipts")
    def list(self, request):
        po = request.query_params.get("purchase_order")
        qs = GoodsReceiptRepository.list(purchase_order_id=int(po) if po and po.isdigit() else None)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(tags=["goods-receipts"], summary="Record a goods receipt")
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt = GoodsReceiptService.create(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(receipt).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["goods-receipts"], summary="Get a goods receipt")
    def retrieve(self, request, pk=None):
        receipt = GoodsReceiptRepository.get(pk)
        if receipt is None:
            raise NotFound("Goods receipt not found.")
        return Response(self.get_serializer(receipt).data)
