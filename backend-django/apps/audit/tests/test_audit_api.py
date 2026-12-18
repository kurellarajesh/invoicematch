import pytest

from apps.audit.models import AuditLog

pytestmark = pytest.mark.django_db
INV = "/api/v1/invoices/"
LOGS = "/api/v1/audit-logs/"


def actions(entity_id=None, entity_type="invoice"):
    qs = AuditLog.objects.filter(entity_type=entity_type)
    if entity_id:
        qs = qs.filter(entity_id=entity_id)
    return [a for a in qs.order_by("id").values_list("action", flat=True)]


def test_invoice_lifecycle_is_fully_audited(clerk, approver, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    c.post(f"{INV}{inv['id']}/submit-for-approval/")
    as_user(approver).post(f"{INV}{inv['id']}/approve/", {"comment": "ok"}, format="json")

    assert actions(inv["id"]) == [
        "invoice.submitted", "invoice.matched", "invoice.sent_for_approval", "invoice.approved_level",
    ]
    first = AuditLog.objects.filter(action="invoice.submitted").get()
    assert first.actor == clerk and first.actor_email == "clerk@example.com"
    assert "INV-1001" in first.summary


def test_rejection_and_exception_resolution_are_audited(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    invoice_payload["lines"][0]["unit_price"] = "99.00"
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    exc_id = c.get("/api/v1/match-exceptions/").json()["results"][0]["id"]
    c.post(f"/api/v1/match-exceptions/{exc_id}/resolve/", {"note": "Agreed"}, format="json")
    c.post(f"{INV}{inv['id']}/reject/", {"reason": "n/a"}, format="json")  # already MATCHED -> 409, not audited
    assert "exception.resolved" in actions(inv["id"])
    assert "invoice.rejected" not in actions(inv["id"])


def test_admin_actions_and_master_data_are_audited(admin, clerk, viewer, as_user, po_payload):
    as_user(admin).patch(f"/api/v1/users/{viewer.pk}/role/", {"role": "APPROVER"}, format="json")
    as_user(admin).patch("/api/v1/matching-rules/", {"price_tolerance_pct": "3"}, format="json")
    po = as_user(clerk).post("/api/v1/purchase-orders/", po_payload, format="json").json()
    as_user(clerk).post(f"/api/v1/purchase-orders/{po['id']}/issue/")
    names = set(AuditLog.objects.values_list("action", flat=True))
    assert {"user.role_changed", "rules.updated", "po.created", "po.issued"} <= names
    role_entry = AuditLog.objects.get(action="user.role_changed")
    assert role_entry.metadata["to"] == "APPROVER" and role_entry.actor == admin


def test_failed_actions_leave_no_audit_entry(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    c.post(INV, invoice_payload, format="json")
    before = AuditLog.objects.count()
    assert c.post(INV, invoice_payload, format="json").status_code == 409  # duplicate invoice
    assert AuditLog.objects.count() == before


def test_audit_log_is_admin_only_and_filterable(admin, clerk, viewer, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    assert as_user(clerk).get(LOGS).status_code == 403
    assert as_user(viewer).get(LOGS).status_code == 403
    a = as_user(admin)
    assert a.get(LOGS).json()["count"] >= 2
    only = a.get(LOGS, {"action": "invoice.matched"}).json()
    assert only["count"] == 1 and only["results"][0]["entity_id"] == inv["id"]
    assert a.get(LOGS, {"entity_type": "invoice", "entity_id": inv["id"]}).json()["count"] == 2
    assert a.get(LOGS, {"actor": clerk.pk}).json()["count"] >= 2


def test_invoice_history_timeline_is_readable_by_everyone_signed_in(clerk, viewer, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    history = as_user(viewer).get(f"{INV}{inv['id']}/history/").json()
    assert [h["action"] for h in history] == ["invoice.submitted", "invoice.matched"]
    from rest_framework.test import APIClient
    assert APIClient().get(f"{INV}{inv['id']}/history/").status_code == 401
