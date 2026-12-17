import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

FORGOT = "/api/v1/auth/forgot-password/"
RESET = "/api/v1/auth/reset-password/"
LOGIN = "/api/v1/auth/login/"
OLD, NEW = "Str0ng-Pass!42", "Brand-New-Pass#77"


@pytest.fixture
def user():
    return User.objects.create_user("jane@example.com", OLD, first_name="Jane")


def extract(link_mail):
    match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", link_mail.body)
    return match.group(1), match.group(2)


def test_forgot_sends_email_with_reset_link(user):
    resp = APIClient().post(FORGOT, {"email": user.email}, format="json")
    assert resp.status_code == 200
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [user.email]
    assert "reset-password?uid=" in mail.outbox[0].body


def test_forgot_does_not_reveal_unknown_emails():
    resp = APIClient().post(FORGOT, {"email": "nobody@example.com"}, format="json")
    known = resp.json()
    assert resp.status_code == 200
    assert mail.outbox == []
    assert "reset link has been sent" in known["detail"]


def test_reset_password_flow_and_token_is_single_use(user):
    client = APIClient()
    client.post(FORGOT, {"email": user.email}, format="json")
    uid, token = extract(mail.outbox[0])
    assert client.post(RESET, {"uid": uid, "token": token, "new_password": NEW}, format="json").status_code == 200
    assert client.post(LOGIN, {"email": user.email, "password": NEW}, format="json").status_code == 200
    # Reusing the same link fails because the password hash changed.
    again = client.post(RESET, {"uid": uid, "token": token, "new_password": "Another-Pass#88"}, format="json")
    assert again.status_code == 400


def test_reset_rejects_bad_token_and_bad_uid(user):
    client = APIClient()
    assert client.post(RESET, {"uid": "bad", "token": "bad", "new_password": NEW}, format="json").status_code == 400
    client.post(FORGOT, {"email": user.email}, format="json")
    uid, _ = extract(mail.outbox[0])
    assert client.post(RESET, {"uid": uid, "token": "wrong-token", "new_password": NEW}, format="json").status_code == 400


def test_reset_enforces_password_strength(user):
    client = APIClient()
    client.post(FORGOT, {"email": user.email}, format="json")
    uid, token = extract(mail.outbox[0])
    resp = client.post(RESET, {"uid": uid, "token": token, "new_password": "123"}, format="json")
    assert resp.status_code == 400
    assert "new_password" in resp.json()["error"]["details"]
