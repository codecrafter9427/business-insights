"""FastAPI entrypoint — Business Insights Milestone 7."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import http_exception_handler
from app.schemas.common import HealthResponse, ReadyResponse
from app.services.credential_vault import (
    ConnectorCredentialsKeyError,
    assert_connectors_vault_ready,
)

settings = get_settings()

APP_VERSION = "0.7.0-m7"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Fail-closed: refuse to boot connectors mode with a weak/default vault key.
    if settings.connectors_enabled:
        assert_connectors_vault_ready()
    yield


app = FastAPI(
    title=settings.app_name,
    version=APP_VERSION,
    lifespan=lifespan,
    description=(
        "Business Insights API — Milestone 7 (security, testing, CI, monitoring, "
        "data ops hardening). Seed/CSV/DemoAI remain the default path. "
        "No paid APIs or BI SaaS. Not a security certification or GA claim."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(HTTPException, http_exception_handler)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    """Liveness — process is up (no dependency checks)."""
    return HealthResponse(version=APP_VERSION)


@app.get("/ready", response_model=ReadyResponse, tags=["health"])
@app.get("/health/ready", response_model=ReadyResponse, tags=["health"], include_in_schema=False)
def ready(response: Response) -> ReadyResponse:
    """Readiness — database reachable; connector vault OK when connectors enabled."""
    db_status = "ok"
    vault_status = "n/a"
    detail: str | None = None
    overall = "ok"

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 — surface any DB connectivity failure
        db_status = "error"
        overall = "not_ready"
        detail = f"database_unreachable:{exc.__class__.__name__}"

    cfg = get_settings()
    if cfg.connectors_enabled:
        try:
            assert_connectors_vault_ready()
            vault_status = "ok"
        except ConnectorCredentialsKeyError as exc:
            vault_status = "error"
            overall = "not_ready"
            detail = exc.code

    if overall != "ok":
        response.status_code = 503

    return ReadyResponse(
        status=overall,
        version=APP_VERSION,
        database=db_status,
        connectors_enabled=cfg.connectors_enabled,
        connector_vault=vault_status,
        detail=detail,
    )


app.include_router(api_router, prefix=settings.api_v1_prefix)
