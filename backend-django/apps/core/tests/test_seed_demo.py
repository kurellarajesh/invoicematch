import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.invoices.models import Invoice
from apps.matching.models import MatchException
from apps.procurement.models import GoodsReceipt, PurchaseOrder, Vendor

pytestmark = pytest.mark.django_db


def test_seed_demo_creates_a_consistent_data_set(capsys):
    call_command("seed_demo")
    assert User.objects.count() == 4
    assert Vendor.objects.count() == 2
    assert PurchaseOrder.objects.count() == 3
    assert GoodsReceipt.objects.count() == 2
    statuses = dict(Invoice.objects.values_list("invoice_number", "status"))
    assert statuses == {"SS-2026-001": "PENDING_APPROVAL", "DC-7781": "EXCEPTION", "SS-2026-002": "SUBMITTED"}
    assert MatchException.objects.filter(invoice__invoice_number="DC-7781").exists()
    assert AuditLog.objects.exists()  # it used the service layer, so the audit trail exists too
    assert "Demo data created" in capsys.readouterr().out


def test_seed_demo_is_idempotent(capsys):
    call_command("seed_demo")
    capsys.readouterr()
    call_command("seed_demo")
    assert "already exists" in capsys.readouterr().out
    assert User.objects.count() == 4 and Invoice.objects.count() == 3


def test_demo_users_can_log_in():
    from rest_framework.test import APIClient
    call_command("seed_demo")
    resp = APIClient().post("/api/v1/auth/login/", {"email": "approver@demo.local", "password": "Demo-Pass#2026"}, format="json")
    assert resp.status_code == 200 and resp.json()["user"]["role"] == "APPROVER"
