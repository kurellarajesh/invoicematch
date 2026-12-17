import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db
USERS = "/api/v1/users/"


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def admin():
    return User.objects.create_user("admin@example.com", "pass12345", first_name="Admin", role=Role.ADMIN)


@pytest.fixture
def viewer():
    return User.objects.create_user("v@example.com", "pass12345", first_name="Vic")


def test_non_admin_cannot_list_users(viewer):
    assert client_for(viewer).get(USERS).status_code == 403


def test_anonymous_gets_401():
    assert APIClient().get(USERS).status_code == 401


def test_admin_lists_and_filters_users(admin, viewer):
    c = client_for(admin)
    assert len(c.get(USERS).json()) == 2
    assert [u["email"] for u in c.get(USERS, {"search": "vic"}).json()] == ["v@example.com"]
    assert [u["email"] for u in c.get(USERS, {"role": "ADMIN"}).json()] == ["admin@example.com"]


def test_admin_changes_role(admin, viewer):
    resp = client_for(admin).patch(f"{USERS}{viewer.pk}/role/", {"role": "AP_CLERK"}, format="json")
    assert resp.status_code == 200
    viewer.refresh_from_db()
    assert viewer.role == Role.AP_CLERK


def test_invalid_role_rejected(admin, viewer):
    resp = client_for(admin).patch(f"{USERS}{viewer.pk}/role/", {"role": "GOD"}, format="json")
    assert resp.status_code == 400


def test_non_admin_cannot_change_roles(viewer):
    other = User.objects.create_user("o@example.com", "pass12345", first_name="O")
    assert client_for(viewer).patch(f"{USERS}{other.pk}/role/", {"role": "ADMIN"}, format="json").status_code == 403


def test_cannot_demote_last_admin(admin):
    resp = client_for(admin).patch(f"{USERS}{admin.pk}/role/", {"role": "VIEWER"}, format="json")
    assert resp.status_code == 409


def test_admin_can_deactivate_user(admin, viewer):
    resp = client_for(admin).patch(f"{USERS}{viewer.pk}/role/", {"role": "VIEWER", "is_active": False}, format="json")
    assert resp.status_code == 200
    viewer.refresh_from_db()
    assert viewer.is_active is False
