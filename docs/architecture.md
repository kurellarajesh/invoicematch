# Architecture

## Components

```mermaid
flowchart LR
  UI[React + Vite] -->|/api| API[Django REST API]
  UI -->|/import-api| IMP[FastAPI import service]
  IMP -->|"public REST API, caller's JWT"| API
  API --> DB[(MySQL 8)]
  API -.->|optional| LLM[Ollama / Gemma 3]
```

| Component | Responsibility | Owns data? |
|---|---|---|
| `backend-django` | Schema and migrations, auth, business rules, matching, approvals, audit log, chat history | Yes (single source of truth) |
| `import-service` | Validate CSV files, fan out invoice creation, report per invoice | No (stateless) |
| `frontend` | Minimal UI for every workflow | No |

### Why the import service is separate
Bulk import is I/O-bound fan-out (many HTTP calls) and benefits from `asyncio` with bounded concurrency. It talks only to
Django's public API with the *caller's* token, so permissions, validation and the audit trail stay identical to manual entry. It
verifies the JWT locally (shared signing key) and only admits Admin and AP Clerk roles.

## Django layering
```
views (HTTP, serializers)  ->  services (business rules, transactions)  ->  repositories (ORM queries)  ->  models
```
Apps: `accounts`, `core` (errors, permissions, pagination, health, seed command), `procurement`, `invoices`, `matching`,
`approvals`, `audit`, `dashboard`, `chatbot`. `matching/engine.py` is framework-free.

## Data model

```mermaid
erDiagram
  USER ||--o{ AUDIT_LOG : "acts in"
  VENDOR ||--o{ PURCHASE_ORDER : receives
  PURCHASE_ORDER ||--|{ PO_LINE : has
  PURCHASE_ORDER ||--o{ GOODS_RECEIPT : "received by"
  GOODS_RECEIPT ||--|{ RECEIPT_LINE : has
  PO_LINE ||--o{ RECEIPT_LINE : "received as"
  VENDOR ||--o{ INVOICE : bills
  PURCHASE_ORDER ||--o{ INVOICE : "billed against"
  INVOICE ||--|{ INVOICE_LINE : has
  PO_LINE ||--o{ INVOICE_LINE : "billed as"
  INVOICE ||--o{ MATCH_EXCEPTION : "flagged with"
  INVOICE ||--o{ INVOICE_APPROVAL : "needs"
  USER ||--o{ CHAT_MESSAGE : writes
```

Key constraints: unique `(vendor, invoice_number)`; unique `(invoice, po_line)`; database `CHECK`s for positive quantities and
non-negative prices; unique `(invoice, level)` for approvals; foreign keys to vendors and POs are `PROTECT` so history cannot be orphaned.

## State machines

**Purchase order**
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> ISSUED
  DRAFT --> CANCELLED
  ISSUED --> CANCELLED: only before any receipt
  ISSUED --> PARTIALLY_RECEIVED
  ISSUED --> FULLY_RECEIVED
  PARTIALLY_RECEIVED --> FULLY_RECEIVED
```

**Invoice**
```mermaid
stateDiagram-v2
  [*] --> SUBMITTED
  SUBMITTED --> MATCHED: no discrepancies
  SUBMITTED --> EXCEPTION: discrepancies found
  EXCEPTION --> MATCHED: all exceptions resolved, or re-match after goods arrive
  SUBMITTED --> REJECTED
  EXCEPTION --> REJECTED
  MATCHED --> PENDING_APPROVAL
  PENDING_APPROVAL --> APPROVED: all required levels approve
  PENDING_APPROVAL --> REJECTED: any level declines
```

## Matching rules (per invoice line)

| Code | Raised when |
|---|---|
| `PRICE_VARIANCE` | invoiced unit price differs from the PO price by more than the price tolerance |
| `NOT_RECEIVED` | nothing has been received against the PO line |
| `QTY_EXCEEDS_RECEIVED` | cumulative billed quantity (including earlier claiming invoices) exceeds received quantity plus tolerance |
| `QTY_EXCEEDS_ORDERED` | cumulative billed quantity exceeds ordered quantity plus tolerance |
| `INVOICE_BEFORE_PO` | the invoice is dated before the PO (header-level) |

Tolerances (price %, quantity %) and the second-approval threshold are editable by an admin at runtime.

## Approval levels
- Level 1 is always required (Approver or Admin).
- Level 2 is added when the invoice total (lines + tax) is above `second_approval_threshold`; only an Admin can give it.
- The submitter can never approve; the level-2 approver must differ from the level-1 approver.
- A decline at any level rejects the invoice (reason mandatory) and cancels the remaining levels.

## Security notes
- Passwords hashed by Django; password validators enforced on register, change and reset.
- Access tokens last 15 minutes; refresh tokens rotate on use and are blacklisted on logout or password change.
- Forgot-password never reveals whether an email exists; reset links are signed, single-use and expire in 1 hour.
- Roles are enforced on the server for every endpoint; the UI hiding buttons is only a convenience.
- Self-registration cannot choose a role; the last active admin cannot be demoted.
- Secrets come from environment variables; `.env` files are git-ignored.
