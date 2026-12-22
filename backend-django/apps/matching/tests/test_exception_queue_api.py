import pytest

pytestmark = pytest.mark.django_db
INVOICES = "/api/v1/invoices/"
EXC = "/api/v1/match-exceptions/"


@pytest.fixture
def two_exception_invoice(clerk, as_user, invoice_payload):
    """An invoice with a price variance on both lines, already matched (so it has 2 open exceptions)."""
    c = as_user(clerk)
    invoice_payload["lines"][0]["unit_price"] = "70.00"
    invoice_payload["lines"][1]["unit_price"] = "500.00"
    inv = c.post(INVOICES, invoice_payload, format="json").json()
    c.post(f"{INVOICES}{inv['id']}/match/")
    return inv


def test_exception_queue_lists_and_filters(clerk, viewer, as_user, two_exception_invoice):
    body = as_user(viewer).get(EXC, {"status": "OPEN"}).json()
    assert body["count"] == 2
    assert {e["code"] for e in body["results"]} == {"PRICE_VARIANCE"}
    assert as_user(viewer).get(EXC, {"status": "RESOLVED"}).json()["count"] == 0
    assert as_user(viewer).get(EXC, {"invoice": two_exception_invoice["id"]}).json()["count"] == 2
    assert as_user(viewer).get(EXC, {"code": "NOT_RECEIVED"}).json()["count"] == 0


def test_resolving_all_exceptions_clears_the_invoice(clerk, as_user, two_exception_invoice):
    c = as_user(clerk)
    ids = [e["id"] for e in c.get(EXC).json()["results"]]
    first = c.post(f"{EXC}{ids[0]}/resolve/", {"note": "Vendor price increase agreed by phone"}, format="json")
    assert first.status_code == 200
    assert first.json()["status"] == "RESOLVED" and first.json()["resolved_by"] is not None
    assert c.get(f"{INVOICES}{two_exception_invoice['id']}/").json()["status"] == "EXCEPTION"  # one still open
    c.post(f"{EXC}{ids[1]}/resolve/", {"note": "Approved by procurement head"}, format="json")
    assert c.get(f"{INVOICES}{two_exception_invoice['id']}/").json()["status"] == "MATCHED"


def test_resolve_requires_note_and_cannot_repeat(clerk, as_user, two_exception_invoice):
    c = as_user(clerk)
    exc_id = c.get(EXC).json()["results"][0]["id"]
    assert c.post(f"{EXC}{exc_id}/resolve/", {}, format="json").status_code == 400
    assert c.post(f"{EXC}{exc_id}/resolve/", {"note": "ok"}, format="json").status_code == 200
    assert c.post(f"{EXC}{exc_id}/resolve/", {"note": "again"}, format="json").status_code == 409


def test_only_admin_and_clerk_can_resolve(viewer, approver, as_user, two_exception_invoice):
    exc_id = as_user(viewer).get(EXC).json()["results"][0]["id"]
    assert as_user(viewer).post(f"{EXC}{exc_id}/resolve/", {"note": "x"}, format="json").status_code == 403
    assert as_user(approver).post(f"{EXC}{exc_id}/resolve/", {"note": "x"}, format="json").status_code == 403
    assert as_user(viewer).get(f"{EXC}9999/").status_code == 404


def test_reject_invoice_with_reason(clerk, as_user, two_exception_invoice):
    c = as_user(clerk)
    url = f"{INVOICES}{two_exception_invoice['id']}/reject/"
    assert c.post(url, {}, format="json").status_code == 400  # reason is mandatory
    resp = c.post(url, {"reason": "Prices do not match the contract"}, format="json")
    assert resp.status_code == 200
    assert resp.json()["status"] == "REJECTED"
    assert resp.json()["rejection_reason"] == "Prices do not match the contract"
    assert c.post(url, {"reason": "again"}, format="json").status_code == 409


def test_matched_invoice_cannot_be_rejected_here(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    inv = c.post(INVOICES, invoice_payload, format="json").json()
    c.post(f"{INVOICES}{inv['id']}/match/")
    assert c.post(f"{INVOICES}{inv['id']}/reject/", {"reason": "x"}, format="json").status_code == 409


def test_exceptions_of_one_invoice_are_listed_in_line_order(clerk, as_user, two_exception_invoice):
    results = as_user(clerk).get(EXC, {"invoice": two_exception_invoice["id"]}).json()["results"]
    assert [e["line_number"] for e in results] == [1, 2]
