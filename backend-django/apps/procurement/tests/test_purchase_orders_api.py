from decimal import Decimal

import pytest

from apps.procurement.models import PurchaseOrder, Vendor

pytestmark = pytest.mark.django_db
URL = "/api/v1/purchase-orders/"


def create(client, payload):
    return client.post(URL, payload, format="json")


def test_create_po_generates_number_lines_and_total(clerk, as_user, po_payload):
    resp = create(as_user(clerk), po_payload)
    body = resp.json()
    assert resp.status_code == 201
    assert body["status"] == "DRAFT"
    assert body["po_number"].startswith("PO-") and body["po_number"].endswith(f"{body['id']:05d}")
    assert [l["line_number"] for l in body["lines"]] == [1, 2]
    # 100 * 55.50 + 40 * 380.00 = 5550 + 15200
    assert Decimal(body["total_amount"]) == Decimal("20750.00")


def test_po_requires_at_least_one_line(clerk, as_user, vendor):
    assert create(as_user(clerk), {"vendor": vendor.pk, "lines": []}).status_code == 400


def test_line_validation(clerk, as_user, vendor):
    bad = {"vendor": vendor.pk, "lines": [{"description": "x", "quantity": "0", "unit_price": "10"}]}
    assert create(as_user(clerk), bad).status_code == 400
    bad["lines"][0].update(quantity="1", unit_price="-5")
    assert create(as_user(clerk), bad).status_code == 400


def test_inactive_vendor_rejected(clerk, as_user, vendor, po_payload):
    Vendor.objects.filter(pk=vendor.pk).update(is_active=False)
    assert create(as_user(clerk), po_payload).status_code == 409


def test_expected_date_cannot_precede_order_date(clerk, as_user, po_payload):
    po_payload.update(order_date="2026-05-10", expected_date="2026-05-01")
    assert create(as_user(clerk), po_payload).status_code == 400


def test_permissions(viewer, approver, clerk, as_user, po_payload):
    assert create(as_user(viewer), po_payload).status_code == 403
    assert create(as_user(approver), po_payload).status_code == 403
    create(as_user(clerk), po_payload)
    assert as_user(viewer).get(URL).status_code == 200


def test_issue_then_cannot_edit(clerk, as_user, po_payload):
    c = as_user(clerk)
    po_id = create(c, po_payload).json()["id"]
    assert c.post(f"{URL}{po_id}/issue/").json()["status"] == "ISSUED"
    assert c.patch(f"{URL}{po_id}/", {"notes": "late edit"}, format="json").status_code == 409
    assert c.post(f"{URL}{po_id}/issue/").status_code == 409  # cannot issue twice


def test_edit_draft_replaces_lines(clerk, as_user, po_payload):
    c = as_user(clerk)
    po_id = create(c, po_payload).json()["id"]
    resp = c.patch(f"{URL}{po_id}/", {"lines": [{"description": "Only item", "quantity": "2", "unit_price": "10"}]}, format="json")
    assert resp.status_code == 200
    assert len(resp.json()["lines"]) == 1
    assert Decimal(resp.json()["total_amount"]) == Decimal("20.00")


def test_cancel_and_terminal_state(clerk, as_user, po_payload):
    c = as_user(clerk)
    po_id = create(c, po_payload).json()["id"]
    assert c.post(f"{URL}{po_id}/cancel/").json()["status"] == "CANCELLED"
    assert c.post(f"{URL}{po_id}/issue/").status_code == 409


def test_list_filters(clerk, as_user, po_payload):
    c = as_user(clerk)
    first = create(c, po_payload).json()["id"]
    create(c, po_payload)
    c.post(f"{URL}{first}/issue/")
    assert c.get(URL, {"status": "ISSUED"}).json()["count"] == 1
    assert c.get(URL, {"vendor": po_payload["vendor"]}).json()["count"] == 2
    assert c.get(URL, {"search": "Acme"}).json()["count"] == 2


def test_missing_po_is_404(clerk, as_user):
    assert as_user(clerk).get(f"{URL}999/").status_code == 404


def test_db_rejects_non_positive_quantity(vendor):
    from django.db import IntegrityError, transaction
    from apps.procurement.models import PurchaseOrderLine
    po = PurchaseOrder.objects.create(vendor=vendor)
    with pytest.raises(IntegrityError), transaction.atomic():
        PurchaseOrderLine.objects.create(purchase_order=po, line_number=1, description="x", quantity=0, unit_price=1)
