from rest_framework import serializers

from apps.procurement.models import Vendor


class VendorSerializer(serializers.ModelSerializer):
    code = serializers.RegexField(r"^[A-Za-z0-9-]{2,20}$", error_messages={"invalid": "Use 2-20 letters, digits or hyphens."})

    class Meta:
        model = Vendor
        fields = [
            "id", "name", "code", "email", "phone", "tax_id", "address",
            "payment_terms_days", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]
