# InvoiceMatch

Accounts-payable **three-way matching** platform. It compares a vendor **invoice** against the
**purchase order** and the **goods receipt**, applies configurable tolerance rules, routes
discrepancies to an exception queue, and drives a multi-level approval workflow with a full audit trail.

## Problem
Finance teams often verify invoices by hand against purchase orders and delivery records. That is slow,
error-prone, and hard to audit. InvoiceMatch automates the comparison and leaves people only the exceptions.

## Planned architecture
| Component | Tech | Responsibility |
|---|---|---|
| `backend-django/` | Python, Django, Django REST Framework, MySQL | System of record: users and roles, vendors, purchase orders, receipts, invoices, approvals, audit log |
| `matching-service/` | Python, FastAPI | Async service for bulk invoice ingestion and the matching engine |
| `frontend/` | React, Vite | Minimal UI: auth, dashboard, invoices, exception queue, approvals, chatbot |

## Status
Work in progress. Features are added one commit at a time; see the commit history.
