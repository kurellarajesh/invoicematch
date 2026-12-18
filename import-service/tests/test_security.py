from app.security import require_roles


def auth(token_value):
    return {"Authorization": f"Bearer {token_value}"}


async def test_valid_token_identifies_the_user(client, token):
    resp = await client.get("/v1/whoami", headers=auth(token(role="ADMIN", user_id=3, email="a@x.com")))
    assert resp.status_code == 200
    assert resp.json() == {"user_id": 3, "email": "a@x.com", "role": "ADMIN"}


async def test_missing_token_is_401(client):
    resp = await client.get("/v1/whoami")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "not_authenticated"


async def test_expired_token_is_rejected(client, token):
    resp = await client.get("/v1/whoami", headers=auth(token(exp_in=-10)))
    assert resp.status_code == 401
    assert "expired" in resp.json()["error"]["message"]


async def test_token_signed_with_wrong_secret_is_rejected(client, token):
    resp = await client.get("/v1/whoami", headers=auth(token(secret="a-completely-different-secret-key-9999")))
    assert resp.status_code == 401


async def test_garbage_token_is_rejected(client):
    assert (await client.get("/v1/whoami", headers=auth("not.a.jwt"))).status_code == 401


async def test_refresh_token_cannot_be_used_as_access_token(client, token):
    assert (await client.get("/v1/whoami", headers=auth(token(token_type="refresh")))).status_code == 401


async def test_token_without_role_claim_is_rejected(client):
    import jwt, time
    from tests.conftest import SECRET
    no_role = jwt.encode({"token_type": "access", "user_id": 1, "exp": int(time.time()) + 60}, SECRET, algorithm="HS256")
    assert (await client.get("/v1/whoami", headers=auth(no_role))).status_code == 401


def test_require_roles_guard():
    import pytest
    from fastapi import HTTPException
    from app.security import CurrentUser

    guard = require_roles("ADMIN", "AP_CLERK")
    assert guard(CurrentUser(user_id=1, email="a", role="AP_CLERK", token="t")).role == "AP_CLERK"
    with pytest.raises(HTTPException) as exc:
        guard(CurrentUser(user_id=2, email="b", role="VIEWER", token="t"))
    assert exc.value.status_code == 403
