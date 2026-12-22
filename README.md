# InvoiceMatch

An accounts-payable platform that performs **three-way matching**. Before a vendor invoice is paid, it is compared
with the **purchase order** (what was ordered, at what price) and the **goods receipt** (what actually arrived).
Clean invoices flow on automatically; discrepancies go to an exception queue; matched invoices go through a
multi-level approval workflow; everything is audited.

## The problem
Finance teams often verify invoices by hand against purchase orders and delivery records. That is slow,
error-prone, and makes double payments and over-billing hard to catch. InvoiceMatch automates the comparison and
leaves people only the exceptions.

## What is built

| Area | Features |
|---|---|
| **Auth & security** | Registration, JWT login/refresh/logout (refresh tokens rotate and are blacklisted), forgot/reset password (signed single-use links), change password (ends all sessions), profile, role-based access control |
| **Procurement** | Vendors (soft delete), purchase orders with line items and a status workflow, goods receipts that reject over-receiving and update PO status |
| **Invoices** | Submission with duplicate-invoice guard, validation against the PO, rejection with mandatory reason |
| **Matching engine** | Price check, receipt check, over-billing check, date check, with admin-configurable tolerances; cumulative billing across invoices; serialized per PO to prevent double-matching |
| **Exception queue** | Every discrepancy stored; resolved one by one with a written note; invoice clears when none remain open |
| **Approvals** | Level 1 (Approver/Admin); invoices above a threshold also need Level 2 (Admin, a *different* person); nobody approves their own submission |
| **Audit log** | Append-only record of key actions, per-invoice timeline, admin search |
| **Dashboard** | Counts and values by status, open exceptions, my pending approvals, top vendors, recent activity |
| **Bulk import** | Separate FastAPI service: CSV upload, per-row validation, concurrent creation, ordered matching, per-invoice report |
| **Assistant** | Simple chat assistant (no RAG) behind a swappable provider: Ollama + Gemma 3, or an `echo` stub |
| **Frontend** | React app: auth pages, protected and role-based routes, dashboard, all workflows above, admin pages, chat panel, About page |

## Architecture

```
 React (Vite)  --/api-->  Django REST API  --->  MySQL
      |                        ^   (system of record: all data, rules, audit)
      |                        |
      +--/import-api-->  FastAPI import service
                         (stateless; verifies the same JWT; calls Django's API as the user)
```

- **Django** owns the schema, migrations, business rules and audit log.
- **FastAPI** is deliberately stateless: no database, no duplicated schema. It validates CSVs and calls Django's public API using the
  caller's own JWT, so Django applies its normal permissions and the audit log names the real user.
- Inside Django each app is layered: `views -> services -> repositories -> models`. The matching engine
  (`apps/matching/engine.py`) is pure Python with no Django imports, so it is trivially unit-testable.

More detail, diagrams and the data model: [docs/architecture.md](docs/architecture.md).

## Tech stack
Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, drf-spectacular (OpenAPI), MySQL 8, FastAPI, httpx, pydantic,
React 19, Vite, React Router, Axios, pytest, Vitest, Testing Library.

## Roles

| | Viewer | AP Clerk | Approver | Admin |
|---|:-:|:-:|:-:|:-:|
| Read vendors, POs, invoices, exceptions, dashboard | yes | yes | yes | yes |
| Create vendors/POs/receipts, submit invoices, match, resolve exceptions, bulk import | | yes | | yes |
| Approve / decline (level 1) | | | yes | yes |
| Approve level 2, change roles, edit rules, read audit log | | | | yes |

New accounts are always Viewers; only an admin can promote them.

## Run it locally (Windows / PowerShell)

Prerequisites: Python 3.12+, Node 20+, MySQL 8, Git.

**1. Database** (MySQL Workbench or `mysql` shell)
```sql
CREATE DATABASE invoicematch CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

**2. Django API**
```powershell
cd backend-django
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # set SECRET_KEY, DB_USER and DB_PASSWORD
python manage.py migrate
python manage.py seed_demo  # optional demo data; prints the demo logins
python manage.py runserver  # http://127.0.0.1:8000  (Swagger: /api/docs/)
```

**3. Import service** (optional, needed only for CSV import)
```powershell
cd import-service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # IMPORT_JWT_SECRET must equal SECRET_KEY from backend-django\.env
uvicorn app.main:app --port 8001
```

**4. Frontend**
```powershell
cd frontend
npm install
npm run dev                 # http://localhost:5173 (proxies /api and /import-api)
```

**5. Assistant** (optional). The default `CHATBOT_PROVIDER=echo` needs nothing. For a real model, install
[Ollama](https://ollama.com), run `ollama pull gemma3`, and set `CHATBOT_PROVIDER=ollama` in `backend-django\.env`.

Password reset emails print to the Django console by default; set the SMTP variables in `.env` to send real mail.

## Tests

```powershell
cd backend-django ; pytest                       # 156 tests (needs MySQL; creates a test database)
cd import-service ; pytest                       # 46 tests
cd frontend       ; npm test                     # 74 tests
```
Also included: `import-service/scripts/e2e_smoke.py` (Django + MySQL + FastAPI together, real JWT hand-off) and
`frontend/scripts/contract_smoke.mjs` (replays the exact payloads the React pages send against a running API).

## Design decisions worth knowing

- **Matching is serialized per purchase order** with a row lock. Without it, two invoices billing the same goods
  could be matched simultaneously and both pass (a double payment). A threaded regression test covers it.
- **Only invoices that passed matching "claim" goods** (Matched, Pending approval, Approved). Merely submitted or
  excepted invoices do not block others.
- **Segregation of duties** is enforced server-side: no self-approval, level 2 must be a different person.
- **Money is exact**: `Decimal` end to end, sent to the client as strings, never floats.
- **Errors share one JSON shape** (`{"error": {"code", "message", "details"}}`) across Django and FastAPI.
- **Soft deletes and immutable records**: vendors are deactivated, goods receipts cannot be edited, the audit log is append-only.

## Known limitations (honest list)
- Not deployed; no Docker setup and no CI pipeline yet.
- JWTs are kept in `localStorage` (simple, but exposed to XSS); refresh-token rotation and blacklisting limit the damage.
- No UI to edit a draft purchase order (the API supports it) or to edit a vendor's invoices after submission (by design).
- The Ollama provider is covered by tests with a mocked server, not against a live model in CI.
- The UI is covered by unit tests, a production build and an API contract check; it has not been through browser automation.
- Currency handling is display-only (INR default); there is no multi-currency conversion.
