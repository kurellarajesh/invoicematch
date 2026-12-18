import pytest

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db
INV = "/api/v1/invoices/"
QUEUE = "/api/v1/approvals/queue/"
RULES = "/api/v1/matching-rules/"


@pytest.fixture
def approver2():
    return User.objects.create_user("approver2@example.com", "pass12345", first_name="Second", role=Role.APPROVER)


@pytest.fixture
def admin2():
    return User.objects.create_user("admin2@example.com", "pass12345", first_name="Boss", role=Role.ADMIN)


@pytest.fixture
def matched_invoice(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    return inv  # total is 20,750: below the default 50,000 second-approval threshold


def send(clerk, as_user, inv):
    return as_user(clerk).post(f"{INV}{inv['id']}/submit-for-approval/")


def test_only_matched_invoices_can_be_sent(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INV, invoice_payload, format="json").json()  # still SUBMITTED, not matched
    assert c.post(f"{INV}{inv['id']}/submit-for-approval/").status_code == 409


def test_single_level_approval_flow(clerk, approver, as_user, matched_invoice):
    resp = send(clerk, as_user, matched_invoice)
    assert resp.status_code == 200 and resp.json()["status"] == "PENDING_APPROVAL"
    steps = as_user(approver).get(f"{INV}{matched_invoice['id']}/approvals/").json()
    assert [(s["level"], s["decision"]) for s in steps] == [(1, "PENDING")]

    assert [i["invoice"] for i in as_user(approver).get(QUEUE).json()] == [matched_invoice["id"]]
    done = as_user(approver).post(f"{INV}{matched_invoice['id']}/approve/", {"comment": "Looks good"}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "APPROVED"
    assert as_user(approver).get(QUEUE).json() == []
    step = as_user(approver).get(f"{INV}{matched_invoice['id']}/approvals/").json()[0]
    assert step["decision"] == "APPROVED" and step["approver_email"] == "approver@example.com"


def test_high_value_invoice_needs_two_levels_with_different_people(clerk, admin, admin2, approver, as_user, matched_invoice):
    as_user(admin).patch(RULES, {"second_approval_threshold": "10000"}, format="json")
    send(clerk, as_user, matched_invoice)
    assert len(as_user(approver).get(f"{INV}{matched_invoice['id']}/approvals/").json()) == 2

    # Level 1: an approver. The admin queue is empty until level 1 is done.
    assert as_user(admin).get(QUEUE).json()[0]["level"] == 1
    mid = as_user(approver).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json").json()
    assert mid["status"] == "PENDING_APPROVAL"

    # Level 2 is admin-only: an approver cannot do it.
    assert as_user(approver).get(QUEUE).json() == []
    assert as_user(approver).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json").status_code == 403

    final = as_user(admin).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json")
    assert final.status_code == 200 and final.json()["status"] == "APPROVED"


def test_same_admin_cannot_give_both_levels(clerk, admin, as_user, matched_invoice):
    as_user(admin).patch(RULES, {"second_approval_threshold": "10000"}, format="json")
    send(clerk, as_user, matched_invoice)
    assert as_user(admin).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json").status_code == 200  # level 1
    again = as_user(admin).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json")
    assert again.status_code == 403
    assert "different person" in again.json()["error"]["message"]
    assert as_user(admin).get(QUEUE).json() == []


def test_cannot_approve_your_own_submission(admin, as_user, invoice_payload):
    c = as_user(admin)  # an admin both submits and tries to approve
    inv = c.post(INV, invoice_payload, format="json").json()
    c.post(f"{INV}{inv['id']}/match/")
    c.post(f"{INV}{inv['id']}/submit-for-approval/")
    resp = c.post(f"{INV}{inv['id']}/approve/", {}, format="json")
    assert resp.status_code == 403 and "submitted" in resp.json()["error"]["message"]
    assert c.get(QUEUE).json() == []


def test_decline_requires_reason_and_rejects_invoice(clerk, approver, as_user, matched_invoice):
    send(clerk, as_user, matched_invoice)
    url = f"{INV}{matched_invoice['id']}/decline/"
    assert as_user(approver).post(url, {}, format="json").status_code == 400
    resp = as_user(approver).post(url, {"comment": "Wrong cost centre"}, format="json")
    assert resp.status_code == 200
    assert resp.json()["status"] == "REJECTED" and resp.json()["rejection_reason"] == "Wrong cost centre"
    assert as_user(approver).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json").status_code == 409


def test_decline_at_level_one_cancels_level_two(clerk, admin, approver, as_user, matched_invoice):
    as_user(admin).patch(RULES, {"second_approval_threshold": "10000"}, format="json")
    send(clerk, as_user, matched_invoice)
    as_user(approver).post(f"{INV}{matched_invoice['id']}/decline/", {"comment": "No"}, format="json")
    steps = as_user(admin).get(f"{INV}{matched_invoice['id']}/approvals/").json()
    assert [s["decision"] for s in steps] == ["DECLINED", "CANCELLED"]


def test_role_restrictions(clerk, viewer, as_user, matched_invoice):
    assert as_user(viewer).post(f"{INV}{matched_invoice['id']}/submit-for-approval/").status_code == 403
    send(clerk, as_user, matched_invoice)
    assert as_user(clerk).post(f"{INV}{matched_invoice['id']}/approve/", {}, format="json").status_code == 403
    assert as_user(viewer).get(QUEUE).status_code == 403


def test_cannot_send_twice(clerk, as_user, matched_invoice):
    send(clerk, as_user, matched_invoice)
    assert send(clerk, as_user, matched_invoice).status_code == 409
