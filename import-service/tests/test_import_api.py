import asyncio

import httpx
import pytest

from app.django_client import DjangoApiClient
from app.main import app
from app.routers_imports import get_django_client

HEADER = "invoice_number,purchase_order_id,invoice_date,po_line_id,quantity,unit_price\n"


class FakeDjango:
    """Stands in for the Django API: records calls and answers like the real one."""

    def __init__(self):
        self.calls, self.next_id, self.in_flight, self.max_in_flight = [], 100, 0, 0
        self.numbers = {}  # invoice id -> invoice number, to check the matching order
        self.down, self.match_fails = False, False

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("connection refused")
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        await asyncio.sleep(0.01)
        self.in_flight -= 1
        body = request.read().decode()
        self.calls.append((request.method, request.url.path, request.headers.get("authorization"), body))

        if request.url.path.endswith("/match/"):
            if self.match_fails:
                return httpx.Response(409, json={"error": {"code": "conflict", "message": "Cannot match.", "details": {}}})
            return httpx.Response(200, json={"invoice": {"status": "MATCHED"}, "exceptions": []})
        if '"DUP"' in body:
            return httpx.Response(409, json={"error": {"code": "conflict", "message": "Invoice DUP has already been submitted.", "details": {}}})
        if '"BADPO"' in body:
            return httpx.Response(400, json={"error": {"code": "validation_error", "message": "Validation failed.", "details": {"lines": ["wrong PO"]}}})
        number = __import__("json").loads(body)["invoice_number"]
        if number.startswith("SLOW-"):  # earlier rows answer later, so creation finishes out of file order
            await asyncio.sleep((10 - int(number.split("-")[1])) * 0.004)
        self.next_id += 1
        self.numbers[self.next_id] = number
        return httpx.Response(201, json={"id": self.next_id})


@pytest.fixture
def django():
    fake = FakeDjango()

    async def override():
        client = DjangoApiClient("http://django/api/v1", 5, transport=httpx.MockTransport(fake))
        yield client
        await client.aclose()

    app.dependency_overrides[get_django_client] = override
    yield fake
    app.dependency_overrides.clear()


def upload(client, token_value, rows, *, params=None, header=HEADER, name="invoices.csv"):
    content = (header + "\n".join(rows) + "\n").encode()
    return client.post("/v1/imports/invoices", params=params, headers={"Authorization": f"Bearer {token_value}"},
                       files={"file": (name, content, "text/csv")})


ROW = "INV-{n},5,2026-01-15,11,10,5.00"


async def test_imports_invoices_and_forwards_the_users_token(client, token, django):
    t = token(role="AP_CLERK")
    resp = await upload(client, t, [ROW.format(n=1), ROW.format(n=2)])
    body = resp.json()
    assert resp.status_code == 200
    assert (body["total_invoices"], body["created"], body["failed"]) == (2, 2, 0)
    assert [r["status"] for r in body["results"]] == ["created", "created"]
    assert all(call[2] == f"Bearer {t}" for call in django.calls)  # acts as the real user
    assert all(call[0] == "POST" and call[1] == "/api/v1/invoices/" for call in django.calls)


async def test_partial_success_reports_each_failure_reason(client, token, django):
    rows = [ROW.format(n=1), "DUP,5,2026-01-15,11,10,5.00", "BADPO,5,2026-01-15,11,10,5.00", "BAD-ROW,5,not-a-date,11,10,5"]
    body = (await upload(client, token(), rows)).json()
    assert (body["created"], body["failed"]) == (1, 3)
    by_number = {r["invoice_number"]: r for r in body["results"]}
    assert "already been submitted" in by_number["DUP"]["errors"][0]
    assert "wrong PO" in by_number["BADPO"]["errors"][0]
    assert "invoice_date" in by_number["BAD-ROW"]["errors"][0]  # caught locally, never sent to Django
    assert len(django.calls) == 3


async def test_auto_match_runs_matching_after_creation(client, token, django):
    body = (await upload(client, token(), [ROW.format(n=1)], params={"auto_match": "true"})).json()
    assert body["results"][0]["match_status"] == "MATCHED"
    assert [c[1] for c in django.calls] == ["/api/v1/invoices/", "/api/v1/invoices/101/match/"]


async def test_match_failure_does_not_lose_the_created_invoice(client, token, django):
    django.match_fails = True
    result = (await upload(client, token(), [ROW.format(n=1)], params={"auto_match": "true"})).json()["results"][0]
    assert result["status"] == "created" and result["invoice_id"] == 101 and result["match_status"] is None
    assert "matching failed" in result["errors"][0]


async def test_concurrency_is_bounded(client, token, django):
    await upload(client, token(), [ROW.format(n=i) for i in range(20)])
    assert 1 < django.max_in_flight <= 5


async def test_django_down_returns_503(client, token, django):
    django.down = True
    resp = await upload(client, token(), [ROW.format(n=1), ROW.format(n=2)])
    assert resp.status_code == 503 and resp.json()["error"]["code"] == "upstream_unavailable"


@pytest.mark.parametrize("role,status", [("VIEWER", 403), ("APPROVER", 403), ("ADMIN", 200), ("AP_CLERK", 200)])
async def test_only_admin_and_clerk_may_import(client, token, django, role, status):
    assert (await upload(client, token(role=role), [ROW.format(n=1)])).status_code == status


async def test_requires_authentication(client, django):
    resp = await client.post("/v1/imports/invoices", files={"file": ("a.csv", b"x", "text/csv")})
    assert resp.status_code == 401


async def test_unusable_csv_is_a_400(client, token, django):
    resp = await upload(client, token(), [], header="invoice_number,quantity\n")
    assert resp.status_code == 400 and "Missing required column" in resp.json()["error"]["message"]
    assert django.calls == []


async def test_oversized_upload_is_rejected(client, token, django, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 50)
    resp = await upload(client, token(), [ROW.format(n=i) for i in range(10)])
    assert resp.status_code == 413
    monkeypatch.undo()


async def test_missing_file_is_a_422(client, token):
    resp = await client.post("/v1/imports/invoices", headers={"Authorization": f"Bearer {token()}"})
    assert resp.status_code == 422 and resp.json()["error"]["code"] == "validation_error"


async def test_invoices_of_one_po_are_matched_in_file_order_despite_out_of_order_creation(client, token, django):
    rows = [f"SLOW-{n},5,2026-01-15,11,10,5.00" for n in range(1, 7)]
    await upload(client, token(), rows, params={"auto_match": "true"})
    matched_order = [django.numbers[int(c[1].split("/")[-3])] for c in django.calls if c[1].endswith("/match/")]
    assert matched_order == [f"SLOW-{n}" for n in range(1, 7)]


async def test_different_pos_are_matched_in_parallel(client, token, django):
    rows = [f"INV-{n},{n},2026-01-15,11,10,5.00" for n in range(1, 5)]  # four different POs
    body = (await upload(client, token(), rows, params={"auto_match": "true"})).json()
    assert body["created"] == 4 and all(r["match_status"] == "MATCHED" for r in body["results"])
    assert django.max_in_flight > 1
