from decimal import Decimal

import pytest

pytestmark = pytest.mark.django_db
URL = "/api/v1/goods-receipts/"
PO_URL = "/api/v1/purchase-orders/"


def receipt(po, quantities):
    return {
        "purchase_order": po["id"],
        "lines": [{"po_line": line["id"], "quantity_received": q} for line, q in zip(po["lines"], quantities) if q],
    }


def test_partial_then_full_receipt_updates_po_status(clerk, as_user, issued_po):
    c = as_user(clerk)
    first = c.post(URL, receipt(issued_po, ["60", "10"]), format="json")
    assert first.status_code == 201
    assert first.json()["receipt_number"].startswith("GR-")
    assert c.get(f"{PO_URL}{issued_po['id']}/").json()["status"] == "PARTIALLY_RECEIVED"

    second = c.post(URL, receipt(issued_po, ["40", "30"]), format="json")
    assert second.status_code == 201
    po = c.get(f"{PO_URL}{issued_po['id']}/").json()
    assert po["status"] == "FULLY_RECEIVED"
    assert [Decimal(l["received_quantity"]) for l in po["lines"]] == [Decimal("100"), Decimal("40")]


def test_cannot_over_receive(clerk, as_user, issued_po):
    c = as_user(clerk)
    resp = c.post(URL, receipt(issued_po, ["101", None]), format="json")
    assert resp.status_code == 409
    assert "remaining" in resp.json()["error"]["message"]
    c.post(URL, receipt(issued_po, ["100", None]), format="json")
    assert c.post(URL, receipt(issued_po, ["1", None]), format="json").status_code == 409


def test_cannot_receive_against_draft_po(clerk, as_user, po_payload):
    c = as_user(clerk)
    draft = c.post(PO_URL, po_payload, format="json").json()
    assert c.post(URL, receipt(draft, ["1", None]), format="json").status_code == 409


def test_line_from_another_po_is_rejected(clerk, as_user, issued_po, po_payload):
    c = as_user(clerk)
    other = c.post(PO_URL, po_payload, format="json").json()
    c.post(f"{PO_URL}{other['id']}/issue/")
    payload = {"purchase_order": issued_po["id"], "lines": [{"po_line": other["lines"][0]["id"], "quantity_received": "1"}]}
    assert c.post(URL, payload, format="json").status_code == 400


def test_duplicate_line_and_empty_lines_rejected(clerk, as_user, issued_po):
    c = as_user(clerk)
    line = issued_po["lines"][0]["id"]
    dup = {"purchase_order": issued_po["id"], "lines": [{"po_line": line, "quantity_received": "1"}] * 2}
    assert c.post(URL, dup, format="json").status_code == 400
    assert c.post(URL, {"purchase_order": issued_po["id"], "lines": []}, format="json").status_code == 400


def test_issued_po_with_receipts_cannot_be_cancelled(clerk, as_user, issued_po):
    c = as_user(clerk)
    c.post(URL, receipt(issued_po, ["10", None]), format="json")
    assert c.post(f"{PO_URL}{issued_po['id']}/cancel/").status_code == 409


def test_permissions_and_immutability(viewer, approver, clerk, as_user, issued_po):
    assert as_user(viewer).post(URL, receipt(issued_po, ["1", None]), format="json").status_code == 403
    assert as_user(approver).post(URL, receipt(issued_po, ["1", None]), format="json").status_code == 403
    rid = as_user(clerk).post(URL, receipt(issued_po, ["1", None]), format="json").json()["id"]
    assert as_user(viewer).get(f"{URL}{rid}/").status_code == 200
    assert as_user(clerk).patch(f"{URL}{rid}/", {}, format="json").status_code == 405
    assert as_user(clerk).delete(f"{URL}{rid}/").status_code == 405


def test_list_filter_by_po(clerk, as_user, issued_po):
    c = as_user(clerk)
    c.post(URL, receipt(issued_po, ["1", None]), format="json")
    assert c.get(URL, {"purchase_order": issued_po["id"]}).json()["count"] == 1
    assert c.get(URL, {"purchase_order": 99999}).json()["count"] == 0
