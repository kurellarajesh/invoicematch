from decimal import Decimal

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
URL = "/api/v1/dashboard/"
INV = "/api/v1/invoices/"


def test_requires_authentication():
    assert APIClient().get(URL).status_code == 401


def test_empty_system_returns_zero_filled_summary(viewer, as_user):
    body = as_user(viewer).get(URL).json()
    assert body["invoices"]["total"] == 0
    assert body["invoices"]["by_status"]["APPROVED"] == 0
    assert body["exceptions"] == {"open": 0, "by_code": {}}
    assert body["purchase_orders"]["by_status"]["DRAFT"] == 0
    assert body["approvals"]["awaiting_me"] == 0
    assert body["top_vendors"] == [] and body["recent_activity"] == []


def test_counts_amounts_exceptions_and_activity(clerk, approver, as_user, invoice_payload):
    c = as_user(clerk)
    good = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{good['id']}/match/")
    c.post(f"{INV}{good['id']}/submit-for-approval/")
    as_user(approver).post(f"{INV}{good['id']}/approve/", {}, format="json")  # -> APPROVED

    bad_payload = {**invoice_payload, "invoice_number": "INV-BAD", "tax_amount": "100.00"}
    bad_payload["lines"] = [{**invoice_payload["lines"][0], "unit_price": "99.00"}]
    bad = c.post(INV, bad_payload, format="json").json()
    c.post(f"{INV}{bad['id']}/match/")  # price variance + exceeds quantities -> EXCEPTION

    body = as_user(approver).get(URL).json()
    inv = body["invoices"]
    assert inv["total"] == 2
    assert inv["by_status"]["APPROVED"] == 1 and inv["by_status"]["EXCEPTION"] == 1
    assert inv["amount_by_status"]["APPROVED"] == "20750.00"  # exact string, not a float
    assert inv["amount_by_status"]["REJECTED"] == "0.00"
    assert Decimal(inv["amount_by_status"]["EXCEPTION"]) == Decimal("10000.00")  # 100 x 99.00 + 100 tax
    assert body["exceptions"]["open"] >= 1 and "PRICE_VARIANCE" in body["exceptions"]["by_code"]
    assert body["purchase_orders"]["by_status"]["FULLY_RECEIVED"] == 1
    assert body["vendors"]["active"] == 1
    assert body["top_vendors"] == [{"vendor": "Acme Supplies", "amount": "20750.00"}]
    assert body["recent_activity"][0]["action"] == "invoice.matched"


def test_awaiting_me_counts_only_what_the_user_can_approve(clerk, approver, viewer, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    c.post(f"{INV}{inv['id']}/submit-for-approval/")
    assert as_user(approver).get(URL).json()["approvals"]["awaiting_me"] == 1
    assert as_user(clerk).get(URL).json()["approvals"]["awaiting_me"] == 0
    assert as_user(viewer).get(URL).json()["approvals"]["awaiting_me"] == 0
