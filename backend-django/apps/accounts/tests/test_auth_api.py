import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db

REGISTER = "/api/v1/auth/register/"
LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/refresh/"
LOGOUT = "/api/v1/auth/logout/"
PAYLOAD = {"email": "Jane@Example.com", "password": "Str0ng-Pass!42", "first_name": "Jane", "last_name": "Doe"}


@pytest.fixture
def client():
    return APIClient()


def login(client, email="jane@example.com", password="Str0ng-Pass!42"):
    return client.post(LOGIN, {"email": email, "password": password}, format="json")


def test_register_creates_viewer_and_hides_password(client):
    resp = client.post(REGISTER, {**PAYLOAD, "role": "ADMIN"}, format="json")
    assert resp.status_code == 201
    assert resp.json()["email"] == "jane@example.com"
    assert resp.json()["role"] == Role.VIEWER  # a client can never choose its own role
    assert "password" not in resp.json()


def test_register_duplicate_email_is_conflict_case_insensitive(client):
    client.post(REGISTER, PAYLOAD, format="json")
    resp = client.post(REGISTER, {**PAYLOAD, "email": "JANE@example.com"}, format="json")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


def test_register_rejects_weak_password(client):
    resp = client.post(REGISTER, {**PAYLOAD, "password": "12345678"}, format="json")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"


def test_register_requires_fields(client):
    resp = client.post(REGISTER, {"email": "x@example.com"}, format="json")
    assert resp.status_code == 400
    assert "password" in resp.json()["error"]["details"]


def test_login_returns_tokens_and_user(client):
    client.post(REGISTER, PAYLOAD, format="json")
    resp = login(client)
    body = resp.json()
    assert resp.status_code == 200
    assert body["access"] and body["refresh"]
    assert body["user"]["email"] == "jane@example.com"


def test_login_wrong_password_is_401_with_error_envelope(client):
    client.post(REGISTER, PAYLOAD, format="json")
    resp = login(client, password="wrong-password")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "authentication_failed"


def test_login_inactive_user_rejected(client):
    client.post(REGISTER, PAYLOAD, format="json")
    User.objects.filter(email="jane@example.com").update(is_active=False)
    assert login(client).status_code == 401


def test_refresh_rotates_token(client):
    client.post(REGISTER, PAYLOAD, format="json")
    refresh = login(client).json()["refresh"]
    resp = client.post(REFRESH, {"refresh": refresh}, format="json")
    assert resp.status_code == 200
    assert resp.json()["access"]
    # The old refresh token was rotated out and must not work again.
    assert client.post(REFRESH, {"refresh": refresh}, format="json").status_code == 401


def test_logout_blacklists_refresh_token(client):
    client.post(REGISTER, PAYLOAD, format="json")
    tokens = login(client).json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.post(LOGOUT, {"refresh": tokens["refresh"]}, format="json").status_code == 204
    client.credentials()
    assert client.post(REFRESH, {"refresh": tokens["refresh"]}, format="json").status_code == 401


def test_logout_requires_authentication(client):
    assert client.post(LOGOUT, {"refresh": "x"}, format="json").status_code == 401


def test_logout_with_garbage_token_is_400(client):
    client.post(REGISTER, PAYLOAD, format="json")
    access = login(client).json()["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert client.post(LOGOUT, {"refresh": "not-a-token"}, format="json").status_code == 400
