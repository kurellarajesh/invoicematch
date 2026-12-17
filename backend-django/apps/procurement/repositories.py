from typing import Optional

from django.db.models import Q

from apps.procurement.models import Vendor


class VendorRepository:
    @staticmethod
    def list(*, search: str = "", is_active: Optional[bool] = None):
        qs = Vendor.objects.all()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search) | Q(tax_id__icontains=search))
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return qs

    @staticmethod
    def get(vendor_id: int) -> Optional[Vendor]:
        return Vendor.objects.filter(pk=vendor_id).first()

    @staticmethod
    def code_exists(code: str, *, exclude_id: Optional[int] = None) -> bool:
        qs = Vendor.objects.filter(code__iexact=code)
        if exclude_id:
            qs = qs.exclude(pk=exclude_id)
        return qs.exists()

    @staticmethod
    def create(**fields) -> Vendor:
        return Vendor.objects.create(**fields)

    @staticmethod
    def update(vendor: Vendor, **fields) -> Vendor:
        for name, value in fields.items():
            setattr(vendor, name, value)
        vendor.save()
        return vendor
