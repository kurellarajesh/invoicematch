import logging
from typing import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile

from app.config import Settings, get_settings
from app.csv_parser import CsvFormatError, parse_invoice_csv
from app.django_client import DjangoApiClient, UpstreamUnavailable
from app.schemas import ImportReport
from app.security import CurrentUser, require_roles
from app.service import ImportService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/imports", tags=["imports"])


async def get_django_client(settings: Settings = Depends(get_settings)) -> AsyncIterator[DjangoApiClient]:
    client = DjangoApiClient(settings.django_api_url, settings.request_timeout_seconds)
    try:
        yield client
    finally:
        await client.aclose()


@router.post("/invoices", response_model=ImportReport, summary="Bulk-import invoices from a CSV file")
async def import_invoices(
    file: UploadFile,
    auto_match: bool = Query(False, description="Run three-way matching on each invoice after it is created."),
    user: CurrentUser = Depends(require_roles("ADMIN", "AP_CLERK")),
    client: DjangoApiClient = Depends(get_django_client),
    settings: Settings = Depends(get_settings),
):
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File is larger than {settings.max_upload_bytes} bytes.")
    try:
        parsed = parse_invoice_csv(content, max_rows=settings.max_rows)
    except CsvFormatError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    logger.info("User id=%s importing %d invoice(s) from %s", user.user_id, len(parsed.valid) + len(parsed.invalid), file.filename)
    try:
        return await ImportService(client, settings.max_concurrency).run(parsed, user.token, auto_match=auto_match)
    except UpstreamUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
