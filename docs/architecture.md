# Architecture (draft)

- Django owns the database schema and migrations (single source of truth).
- FastAPI shares the same MySQL database and validates the same JWTs issued by Django.
- Roles: ADMIN, AP_CLERK, APPROVER, VIEWER.
- Layering inside each Django app: views -> services -> repositories (selectors) -> models.
