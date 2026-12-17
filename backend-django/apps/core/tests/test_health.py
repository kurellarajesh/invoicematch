import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_is_public_and_checks_database():
    resp = APIClient().get("/api/v1/health/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "ok"}


def test_swagger_schema_is_served():
    resp = APIClient().get("/api/schema/")
    assert resp.status_code == 200
