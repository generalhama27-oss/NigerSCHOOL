from fastapi import FastAPI
from sqlalchemy import text

from app.api.v1 import auth, me, users, configuration, portal, school, records, files, teaching, attachments, results, finance, billing, communications, papers, annual, teacher, oversight
from app.core.config import get_settings
from app.db.session import get_engine

settings = get_settings()
app = FastAPI(
    title="NIGER SCHOOL API",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json" if settings.docs_enabled else None,
    docs_url="/api/v1/docs" if settings.docs_enabled else None,
    redoc_url=None,
)
for module in (auth, me, users, configuration, portal, school, records, files, teaching, attachments, results, finance, billing, communications, papers, annual, teacher, oversight):
    app.include_router(module.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}
