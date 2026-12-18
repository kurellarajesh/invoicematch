"""Verifies the JWT that the Django API issued. This service never issues tokens itself."""
from typing import Callable

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    user_id: int
    email: str
    role: str
    token: str  # forwarded to Django so every action is performed as, and audited against, the real user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing bearer token.", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired.", headers={"WWW-Authenticate": "Bearer"})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token.", headers={"WWW-Authenticate": "Bearer"})

    if payload.get("token_type") != "access":
        raise HTTPException(status_code=401, detail="An access token is required.")
    try:
        return CurrentUser(
            user_id=int(payload["user_id"]), email=payload.get("email", ""), role=payload["role"], token=credentials.credentials
        )
    except (KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Token is missing required claims.")


def require_roles(*roles: str) -> Callable:
    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have the required role to perform this action.")
        return user

    return dependency
