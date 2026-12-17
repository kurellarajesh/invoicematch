import pytest
from django.db import IntegrityError

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db


def test_create_user_defaults_to_viewer_and_hashes_password():
    user = User.objects.create_user("Jane@Example.COM", "S3cure-pass!", first_name="Jane")
    assert user.role == Role.VIEWER
    assert user.email == "Jane@example.com"  # domain part is normalized
    assert user.password != "S3cure-pass!"
    assert user.check_password("S3cure-pass!")
    assert not user.is_staff


def test_email_is_required():
    with pytest.raises(ValueError):
        User.objects.create_user("", "pass", first_name="X")


def test_email_must_be_unique():
    User.objects.create_user("a@example.com", "pass12345", first_name="A")
    with pytest.raises(IntegrityError):
        User.objects.create_user("a@example.com", "pass12345", first_name="B")


def test_create_superuser_gets_admin_role():
    admin = User.objects.create_superuser("root@example.com", "pass12345", first_name="Root")
    assert admin.role == Role.ADMIN
    assert admin.is_staff and admin.is_superuser


def test_full_name_property():
    user = User(email="x@example.com", first_name="Ada", last_name="Lovelace")
    assert user.full_name == "Ada Lovelace"
