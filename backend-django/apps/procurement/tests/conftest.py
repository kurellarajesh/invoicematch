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
