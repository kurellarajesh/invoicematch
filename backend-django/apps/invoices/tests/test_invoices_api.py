from datetime import date, timedelta
from decimal import Decimal

import pytest

pytestmark = pytest.mark.django_db
URL = "/api/v1/invoices/"


def submit(client, payload):
    return client.post(URL, payload, format="json")


def test_submit_invoice_derives_vendor_number_due_date_and_total(clerk, as_user, invoice_payload):
    resp = submit(as_user(clerk), invoice_payload)
    body = resp.json()
    assert resp.status_code == 201
    assert body["status"] == "SUBMITTED"
    assert body["invoice_number"] == "INV-1001"  # normalized
    assert body["vendor_name"] == "Acme Supplies"
    assert body["due_date"] == (date.today() + timedelta(days=30)).isoformat()  # vendor terms: 30 days
    assert Decimal(body["subtotal"]) == Decimal("20750.00")
    assert [l["line_number"] for l in body["lines"]] == [1, 2]


def test_total_includes_tax(clerk, as_user, invoice_payload):
    invoice_payload["tax_amount"] = "3735.00"
    assert Decimal(submit(as_user(clerk), invoice_payload).json()["total_amount"]) == Decimal("24485.00")


def test_duplicate_invoice_number_is_rejected_case_insensitively(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    assert submit(c, invoice_payload).status_code == 201
    invoice_payload["invoice_number"] = "INV-1001"
    resp = submit(c, invoice_payload)
    assert resp.status_code == 409
    assert "already been submitted" in resp.json()["error"]["message"]


def test_cannot_invoice_a_draft_po(clerk, as_user, po_payload):
    c = as_user(clerk)
    draft = c.post("/api/v1/purchase-orders/", po_payload, format="json").json()
    payload = {
        "invoice_number": "X1", "purchase_order": draft["id"], "invoice_date": date.today().isoformat(),
        "lines": [{"po_line": draft["lines"][0]["id"], "quantity": "1", "unit_price": "10"}],
    }
    assert submit(c, payload).status_code == 409


def test_line_must_belong_to_the_po(clerk, as_user, invoice_payload, po_payload):
    c = as_user(clerk)
    other = c.post("/api/v1/purchase-orders/", po_payload, format="json").json()
    invoice_payload["lines"][0]["po_line"] = other["lines"][0]["id"]
    assert submit(c, invoice_payload).status_code == 400


def test_validation_rules(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    future = {**invoice_payload, "invoice_date": (date.today() + timedelta(days=3)).isoformat()}
    assert submit(c, future).status_code == 400
    bad_due = {**invoice_payload, "due_date": "2026-01-01"}
    assert submit(c, bad_due).status_code == 400
    dup_line = {**invoice_payload, "lines": [invoice_payload["lines"][0]] * 2}
    assert submit(c, dup_line).status_code == 400
    assert submit(c, {**invoice_payload, "lines": []}).status_code == 400


def test_permissions(viewer, approver, clerk, as_user, invoice_payload):
    assert submit(as_user(viewer), invoice_payload).status_code == 403
    assert submit(as_user(approver), invoice_payload).status_code == 403
    submit(as_user(clerk), invoice_payload)
    assert as_user(viewer).get(URL).status_code == 200


def test_list_filters_and_detail(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv_id = submit(c, invoice_payload).json()["id"]
    assert c.get(URL, {"search": "1001"}).json()["count"] == 1
    assert c.get(URL, {"status": "MATCHED"}).json()["count"] == 0
    assert c.get(f"{URL}{inv_id}/").status_code == 200
    assert c.get(f"{URL}9999/").status_code == 404
