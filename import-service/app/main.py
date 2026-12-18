import logging

from fastapi import FastAPI

from app.errors import register_error_handlers
from app.routers_imports import router as imports_router
from app.routers_system import router as system_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")

app = FastAPI(
    title="InvoiceMatch Import Service",
    description="Stateless service for bulk invoice import. Django remains the system of record.",
    version="1.0.0",
)
register_error_handlers(app)
app.include_router(system_router)
app.include_router(imports_router)


@app.get("/health", tags=["system"], summary="Liveness check")
async def health():
    return {"status": "ok", "service": "import-service"}
