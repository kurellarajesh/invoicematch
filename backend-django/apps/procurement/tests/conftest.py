import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User


def make_user(email, role):
    return User.objects.create_user(email, "pass12345", first_name=email.split("@")[0], role=role)


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def admin():
    return make_user("admin@example.com", Role.ADMIN)


@pytest.fixture
def clerk():
    return make_user("clerk@example.com", Role.AP_CLERK)


@pytest.fixture
def approver():
    return make_user("approver@example.com", Role.APPROVER)


@pytest.fixture
def viewer():
    return make_user("viewer@example.com", Role.VIEWER)


@pytest.fixture
def as_user():
    return client_for


@pytest.fixture
def vendor(db, clerk):
    from apps.procurement.models import Vendor
    return Vendor.objects.create(name="Acme Supplies", code="ACME", created_by=clerk)


@pytest.fixture
def po_payload(vendor):
    return {
        "vendor": vendor.pk,
        "lines": [
            {"description": "Steel rods 12mm", "unit": "KG", "quantity": "100.000", "unit_price": "55.50"},
            {"description": "Cement bags", "unit": "BAG", "quantity": "40", "unit_price": "380.00"},
        ],
    }


@pytest.fixture
def issued_po(clerk, as_user, po_payload):
    c = as_user(clerk)
    po = c.post("/api/v1/purchase-orders/", po_payload, format="json").json()
    return c.post(f"/api/v1/purchase-orders/{po['id']}/issue/").json()
