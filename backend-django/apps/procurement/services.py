import logging

from apps.core.exceptions import ConflictError
from apps.procurement.models import Vendor
from apps.procurement.repositories import VendorRepository

logger = logging.getLogger(__name__)


class VendorService:
    @staticmethod
    def create(*, actor, **data) -> Vendor:
        data["code"] = data["code"].upper()
        if VendorRepository.code_exists(data["code"]):
            raise ConflictError(f"A vendor with code {data['code']} already exists.")
        vendor = VendorRepository.create(created_by=actor, **data)
        logger.info("Vendor %s created by user id=%s", vendor.code, actor.pk)
        return vendor

    @staticmethod
    def update(vendor: Vendor, **data) -> Vendor:
        if "code" in data:
            data["code"] = data["code"].upper()
            if VendorRepository.code_exists(data["code"], exclude_id=vendor.pk):
                raise ConflictError(f"A vendor with code {data['code']} already exists.")
        return VendorRepository.update(vendor, **data)

    @staticmethod
    def deactivate(vendor: Vendor) -> Vendor:
        """Vendors are never hard-deleted: invoices and purchase orders keep referencing them."""
        return VendorRepository.update(vendor, is_active=False)
