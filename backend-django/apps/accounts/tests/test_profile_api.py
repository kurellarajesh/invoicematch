import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

ME = "/api/v1/auth/me/"
CHANGE = "/api/v1/auth/change-password/"
LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/refresh/"
OLD, NEW = "Str0ng-Pass!42", "Brand-New-Pass#77"


@pytest.fixture
def user():
    return User.objects.create_user("jane@example.com", OLD, first_name="Jane", last_name="Doe")


@pytest.fixture
def auth(user):
    client = APIClient()
    tokens = client.post(LOGIN, {"email": user.email, "password": OLD}, format="json").json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client, tokens


def test_me_requires_authentication():
    assert APIClient().get(ME).status_code == 401


def test_get_my_profile(auth):
    client, _ = auth
    resp = client.get(ME)
    assert resp.status_code == 200
    assert resp.json()["email"] == "jane@example.com"
    assert resp.json()["full_name"] == "Jane Doe"


def test_update_profile_only_allows_editable_fields(auth, user):
    client, _ = auth
    resp = client.patch(ME, {"first_name": "Janet", "phone": "9999999999", "role": "ADMIN", "email": "evil@x.com"}, format="json")
    assert resp.status_code == 200
    user.refresh_from_db()
    assert user.first_name == "Janet" and user.phone == "9999999999"
    assert user.role == "VIEWER"  # role cannot be self-assigned
    assert user.email == "jane@example.com"  # email is not editable here


def test_change_password_success_revokes_old_refresh_tokens(auth, user):
    client, tokens = auth
    resp = client.post(CHANGE, {"current_password": OLD, "new_password": NEW}, format="json")
    assert resp.status_code == 204
    user.refresh_from_db()
    assert user.check_password(NEW)
    anon = APIClient()
    assert anon.post(REFRESH, {"refresh": tokens["refresh"]}, format="json").status_code == 401
    assert anon.post(LOGIN, {"email": user.email, "password": NEW}, format="json").status_code == 200


def test_change_password_wrong_current(auth):
    client, _ = auth
    resp = client.post(CHANGE, {"current_password": "nope", "new_password": NEW}, format="json")
    assert resp.status_code == 400
    assert "current_password" in resp.json()["error"]["details"]


def test_change_password_rejects_weak_and_same(auth):
    client, _ = auth
    assert client.post(CHANGE, {"current_password": OLD, "new_password": "123"}, format="json").status_code == 400
    assert client.post(CHANGE, {"current_password": OLD, "new_password": OLD}, format="json").status_code == 400
