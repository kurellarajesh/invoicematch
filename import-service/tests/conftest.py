import os

os.environ.setdefault("IMPORT_JWT_SECRET", "test-secret-key-that-is-long-enough-123456")

import time

import httpx
import jwt
import pytest

SECRET = os.environ["IMPORT_JWT_SECRET"]


def make_token(role="AP_CLERK", user_id=7, email="clerk@example.com", token_type="access", exp_in=600, secret=SECRET, **extra):
    claims = {"token_type": token_type, "user_id": user_id, "email": email, "role": role,
              "exp": int(time.time()) + exp_in, **extra}
    return jwt.encode(claims, secret, algorithm="HS256")


@pytest.fixture
def token():
    return make_token


@pytest.fixture
async def client():
    from app.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
