from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.core.permissions import read_any_write_roles
from apps.procurement.models import Vendor
from apps.procurement.repositories import VendorRepository
from apps.procurement.serializers import VendorSerializer
from apps.procurement.services import VendorService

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
