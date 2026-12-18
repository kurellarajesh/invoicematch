# InvoiceMatch Import Service (FastAPI)

Stateless service for **bulk invoice import from CSV**. Django remains the single system of record; this
service validates the file, then creates invoices through Django's REST API using the caller's own JWT.

## Why a separate service
- Bulk import is I/O-bound fan-out (many HTTP calls), which suits `asyncio` + `httpx` with bounded concurrency.
- It scales and deploys independently of the main API.
- No shared database and no duplicated schema: it only talks to Django's public API, so every invoice is
  validated by Django's rules and audited against the real user.

## How it works
1. Caller sends `POST /v1/imports/invoices` with a CSV and the Django-issued `Authorization: Bearer <JWT>`.
2. The service verifies the JWT signature, expiry, token type and role (`ADMIN` or `AP_CLERK` only).
3. The CSV is parsed and validated row by row. Rows with the same invoice number form one invoice, and an
   invalid row fails only its own invoice.
4. Valid invoices are created in Django concurrently (bounded by `IMPORT_MAX_CONCURRENCY`).
5. With `?auto_match=true`, invoices are matched afterwards. Invoices on the **same PO are matched one at a
   time in file order** (matching is order-sensitive); different POs are matched in parallel.
6. A per-invoice report is returned (created / failed, match status, reasons).

## CSV format (one row per invoice line)
| column | required | notes |
|---|---|---|
| invoice_number | yes | up to 50 chars |
| purchase_order_id | yes | Django PO id |
| invoice_date | yes | `YYYY-MM-DD`, not in the future |
| po_line_id | yes | Django PO line id |
| quantity | yes | greater than 0, up to 3 decimals |
| unit_price | yes | 0 or more, up to 2 decimals |
| due_date | no | defaults to invoice date + vendor payment terms |
| tax_amount | no | must be identical on every row of an invoice |
| description | no | defaults to the PO line description |

## Run locally (Windows PowerShell)
```powershell
cd import-service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env     # set IMPORT_JWT_SECRET = SECRET_KEY from backend-django\.env
uvicorn app.main:app --port 8001 --reload
```
Interactive docs: http://127.0.0.1:8001/docs

## Tests
```powershell
pytest
```
`scripts/e2e_smoke.py` runs a real end-to-end check against a running Django API and this service.
