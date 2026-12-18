from datetime import date, timedelta
from decimal import Decimal

import pytest

pytestmark = pytest.mark.django_db
INVOICES = "/api/v1/invoices/"
RULES = "/api/v1/matching-rules/"


def match_url(invoice_id):
    return f"{INVOICES}{invoice_id}/match/"


def submit(client, payload):
    resp = client.post(INVOICES, payload, format="json")
    assert resp.status_code == 201, resp.content
    return resp.json()


def test_clean_invoice_is_matched(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv = submit(c, invoice_payload)
    resp = c.post(match_url(inv["id"]))
    assert resp.status_code == 200
    assert resp.json()["invoice"]["status"] == "MATCHED"
    assert resp.json()["exceptions"] == []


def test_price_variance_creates_exception(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    invoice_payload["lines"][0]["unit_price"] = "60.00"  # PO price is 55.50
    inv = submit(c, invoice_payload)
    body = c.post(match_url(inv["id"])).json()
    assert body["invoice"]["status"] == "EXCEPTION"
    assert [e["code"] for e in body["exceptions"]] == ["PRICE_VARIANCE"]
    assert body["exceptions"][0]["line_number"] == 1
    assert body["exceptions"][0]["status"] == "OPEN"


def test_invoice_before_goods_arrive_is_flagged(clerk, as_user, issued_po):
    c = as_user(clerk)
    payload = {
        "invoice_number": "EARLY-1", "purchase_order": issued_po["id"], "invoice_date": date.today().isoformat(),
        "lines": [{"po_line": l["id"], "quantity": l["quantity"], "unit_price": l["unit_price"]} for l in issued_po["lines"]],
    }
    inv = submit(c, payload)
    codes = {e["code"] for e in c.post(match_url(inv["id"])).json()["exceptions"]}
    assert codes == {"NOT_RECEIVED"}


def test_double_billing_across_invoices_is_caught(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    first = submit(c, invoice_payload)
    assert c.post(match_url(first["id"])).json()["invoice"]["status"] == "MATCHED"
    second_payload = {**invoice_payload, "invoice_number": "INV-1002"}
    second = submit(c, second_payload)  # bills the same quantities again
    body = c.post(match_url(second["id"])).json()
    assert body["invoice"]["status"] == "EXCEPTION"
    assert {e["code"] for e in body["exceptions"]} == {"QTY_EXCEEDS_RECEIVED", "QTY_EXCEEDS_ORDERED"}


def test_rejected_invoices_do_not_count_as_billed(clerk, as_user, invoice_payload):
    from apps.invoices.models import Invoice
    c = as_user(clerk)
    first = submit(c, invoice_payload)
    Invoice.objects.filter(pk=first["id"]).update(status="REJECTED")
    second = submit(c, {**invoice_payload, "invoice_number": "INV-1002"})
    assert c.post(match_url(second["id"])).json()["invoice"]["status"] == "MATCHED"


def test_rematch_replaces_open_exceptions_after_goods_arrive(clerk, as_user, issued_po):
    c = as_user(clerk)
    payload = {
        "invoice_number": "LATE-1", "purchase_order": issued_po["id"], "invoice_date": date.today().isoformat(),
        "lines": [{"po_line": l["id"], "quantity": l["quantity"], "unit_price": l["unit_price"]} for l in issued_po["lines"]],
    }
    inv = submit(c, payload)
    assert c.post(match_url(inv["id"])).json()["invoice"]["status"] == "EXCEPTION"
    receipt = [{"po_line": l["id"], "quantity_received": l["quantity"]} for l in issued_po["lines"]]
    c.post("/api/v1/goods-receipts/", {"purchase_order": issued_po["id"], "lines": receipt}, format="json")
    again = c.post(match_url(inv["id"])).json()
    assert again["invoice"]["status"] == "MATCHED"
    assert again["exceptions"] == []


def test_matched_invoice_cannot_be_rematched(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv = submit(c, invoice_payload)
    c.post(match_url(inv["id"]))
    assert c.post(match_url(inv["id"])).status_code == 409


def test_tolerance_change_alters_the_outcome(admin, clerk, as_user, invoice_payload):
    invoice_payload["lines"][0]["unit_price"] = "57.00"  # +2.7% vs 55.50
    inv = submit(as_user(clerk), invoice_payload)
    assert as_user(admin).patch(RULES, {"price_tolerance_pct": "5.00"}, format="json").status_code == 200
    assert as_user(clerk).post(match_url(inv["id"])).json()["invoice"]["status"] == "MATCHED"


def test_rules_defaults_and_permissions(admin, clerk, viewer, as_user):
    body = as_user(viewer).get(RULES).json()
    assert Decimal(body["quantity_tolerance_pct"]) == Decimal("2.00")
    assert Decimal(body["price_tolerance_pct"]) == Decimal("1.00")
    assert as_user(clerk).patch(RULES, {"price_tolerance_pct": "9"}, format="json").status_code == 403
    assert as_user(admin).patch(RULES, {"price_tolerance_pct": "150"}, format="json").status_code == 400


def test_match_permissions_and_missing_invoice(viewer, clerk, as_user, invoice_payload):
    inv = submit(as_user(clerk), invoice_payload)
    assert as_user(viewer).post(match_url(inv["id"])).status_code == 403
    assert as_user(clerk).post(match_url(9999)).status_code == 404


def test_invoice_dated_before_the_po_is_flagged(clerk, as_user, invoice_payload):
    invoice_payload["invoice_date"] = (date.today() - timedelta(days=30)).isoformat()
    inv = submit(as_user(clerk), invoice_payload)
    body = as_user(clerk).post(match_url(inv["id"])).json()
    assert [e["code"] for e in body["exceptions"]] == ["INVOICE_BEFORE_PO"]
    assert body["exceptions"][0]["line_number"] is None


def test_unmatched_and_exception_invoices_do_not_block_each_other(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    submitted_only = submit(c, invoice_payload)  # never matched: has not claimed the goods
    bad = {**invoice_payload, "invoice_number": "INV-BAD"}
    bad["lines"] = [{**l, "unit_price": "999.00"} for l in invoice_payload["lines"]]
    in_exception = submit(c, bad)
    assert c.post(match_url(in_exception["id"])).json()["invoice"]["status"] == "EXCEPTION"
    third = submit(c, {**invoice_payload, "invoice_number": "INV-1003"})
    assert c.post(match_url(third["id"])).json()["invoice"]["status"] == "MATCHED"
    assert submitted_only["status"] == "SUBMITTED"
