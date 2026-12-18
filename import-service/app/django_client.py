"""Thin async client for the Django REST API. Every call is made with the end user's own JWT,
so Django applies its normal permissions and records the real user in its audit log."""
import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


class InvoiceRejected(Exception):
    """Django answered with an error for this invoice (validation, duplicate, wrong PO state...)."""


class UpstreamUnavailable(Exception):
    """Django could not be reached at all."""


def _message_from(response: httpx.Response) -> str:
    try:
        error = response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return f"Django API returned HTTP {response.status_code}."
    message = error.get("message", "Request failed.")
    details = error.get("details")
    if isinstance(details, dict) and details:
        flat = "; ".join(f"{field}: {value}" for field, value in details.items())
        return f"{message} {flat}"
    return message


class DjangoApiClient:
    def __init__(self, base_url: str, timeout: float, transport: Optional[httpx.AsyncBaseTransport] = None):
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout, transport=transport)

    async def _post(self, path: str, token: str, json: Optional[dict] = None) -> httpx.Response:
        try:
            return await self._client.post(path, json=json, headers={"Authorization": f"Bearer {token}"})
        except httpx.RequestError as exc:
            logger.error("Django API unreachable: %s", exc)
            raise UpstreamUnavailable("The invoice API is unreachable.") from exc

    async def create_invoice(self, payload: dict, token: str) -> dict:
        response = await self._post("/invoices/", token, payload)
        if response.status_code != 201:
            raise InvoiceRejected(_message_from(response))
        return response.json()

    async def match_invoice(self, invoice_id: int, token: str) -> dict:
        response = await self._post(f"/invoices/{invoice_id}/match/", token)
        if response.status_code != 200:
            raise InvoiceRejected(_message_from(response))
        return response.json()

    async def aclose(self) -> None:
        await self._client.aclose()
