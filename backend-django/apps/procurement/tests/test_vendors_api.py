import pytest

from apps.procurement.models import Vendor

pytestmark = pytest.mark.django_db
URL = "/api/v1/vendors/"
PAYLOAD = {"name": "Acme Supplies Pvt Ltd", "code": "acme-01", "email": "ap@acme.com", "tax_id": "29ABCDE1234F1Z5"}


def test_clerk_creates_vendor_code_is_uppercased(clerk, as_user):
    resp = as_user(clerk).post(URL, PAYLOAD, format="json")
    assert resp.status_code == 201
    assert resp.json()["code"] == "ACME-01"
    assert Vendor.objects.get().created_by == clerk


def test_viewer_can_read_but_not_write(viewer, clerk, as_user):
    as_user(clerk).post(URL, PAYLOAD, format="json")
    assert as_user(viewer).get(URL).status_code == 200
    assert as_user(viewer).post(URL, {**PAYLOAD, "code": "X1"}, format="json").status_code == 403


def test_approver_cannot_create_vendor(approver, as_user):
    assert as_user(approver).post(URL, PAYLOAD, format="json").status_code == 403


def test_anonymous_is_rejected():
    from rest_framework.test import APIClient
    assert APIClient().get(URL).status_code == 401


def test_duplicate_code_conflict(clerk, as_user):
    c = as_user(clerk)
    c.post(URL, PAYLOAD, format="json")
    assert c.post(URL, {**PAYLOAD, "code": "ACME-01"}, format="json").status_code == 409


def test_invalid_code_rejected(clerk, as_user):
    assert as_user(clerk).post(URL, {**PAYLOAD, "code": "bad code!"}, format="json").status_code == 400


def test_update_vendor(clerk, as_user):
    c = as_user(clerk)
    vid = c.post(URL, PAYLOAD, format="json").json()["id"]
    resp = c.patch(f"{URL}{vid}/", {"payment_terms_days": 45}, format="json")
    assert resp.status_code == 200 and resp.json()["payment_terms_days"] == 45


def test_update_to_existing_code_conflicts(clerk, as_user):
    c = as_user(clerk)
    c.post(URL, PAYLOAD, format="json")
    other = c.post(URL, {**PAYLOAD, "code": "OTHER", "name": "Other"}, format="json").json()["id"]
    assert c.patch(f"{URL}{other}/", {"code": "acme-01"}, format="json").status_code == 409


def test_delete_is_a_soft_deactivate(clerk, as_user):
    c = as_user(clerk)
    vid = c.post(URL, PAYLOAD, format="json").json()["id"]
    assert c.delete(f"{URL}{vid}/").status_code == 204
    assert Vendor.objects.get(pk=vid).is_active is False


def test_list_search_filter_and_pagination(clerk, as_user):
    c = as_user(clerk)
    for i in range(3):
        c.post(URL, {"name": f"Vendor {i}", "code": f"V{i}"}, format="json")
    body = c.get(URL, {"search": "V1"}).json()
    assert body["count"] == 1 and body["results"][0]["code"] == "V1"
    assert len(c.get(URL, {"page_size": 2}).json()["results"]) == 2
    c.delete(f"{URL}{Vendor.objects.get(code='V0').pk}/")
    assert c.get(URL, {"is_active": "true"}).json()["count"] == 2


def test_missing_vendor_is_404(clerk, as_user):
    assert as_user(clerk).get(f"{URL}9999/").status_code == 404
