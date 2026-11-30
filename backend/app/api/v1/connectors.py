"""Consumer connector APIs — Admin/Analyst manage; secrets never returned."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import (
    CurrentPrincipal,
    CurrentUser,
    DbSession,
    RequireMutator,
    require_roles,
)
from app.core.errors import AppError
from app.core.security import AuthPrincipal
from app.models import (
    AuditEvent,
    ConnectorConnection,
    ConnectorCredential,
    ConnectorStatus,
    ConnectorSyncRun,
    UserRole,
)
from app.schemas.connectors import (
    ConnectorConnectRequest,
    ConnectorConnectionOut,
    ConnectorCreateRequest,
    ConnectorHealthResponse,
    ConnectorListResponse,
    ConnectorSyncRunOut,
    ConnectorSyncRunsResponse,
)
from app.services.connectors.client import ConnectorHttpError, assert_base_url_allowed
from app.services.connectors.registry import (
    PRODUCT_CATALOG,
    default_base_url,
    product_display_name,
)
from app.services.connectors.sync import run_health_probe, run_sync
from app.services.credential_vault import (
    ConnectorCredentialsKeyError,
    assert_connectors_vault_ready,
    encrypt_secret,
    token_hint,
)

router = APIRouter()

RequireAdmin = Depends(require_roles(UserRole.ADMIN.value))


def _require_connectors_enabled() -> None:
    if not get_settings().connectors_enabled:
        raise AppError(
            403,
            "connectors_disabled",
            "Connectors are disabled. Set CONNECTORS_ENABLED=true to use them.",
        )
    try:
        assert_connectors_vault_ready()
    except ConnectorCredentialsKeyError as exc:
        raise AppError(503, exc.code, exc.message) from exc


def _audit(
    db: Session,
    *,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    action: str,
    entity_id: uuid.UUID | None,
    details: dict[str, Any],
) -> None:
    # Never put secrets in details
    safe = {k: v for k, v in details.items() if k not in {"api_token", "token", "ciphertext"}}
    db.add(
        AuditEvent(
            id=uuid.uuid4(),
            organization_id=org_id,
            actor_user_id=actor_id,
            action=action,
            entity_type="connector_connection",
            entity_id=entity_id,
            details=safe,
        )
    )


def _serialize(conn: ConnectorConnection, db: Session) -> ConnectorConnectionOut:
    cred = db.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == conn.id
        )
    )
    meta = PRODUCT_CATALOG.get(conn.product_key, {})
    return ConnectorConnectionOut(
        id=conn.id,
        product_key=conn.product_key,
        display_name=conn.display_name,
        base_url=conn.base_url,
        status=conn.status,
        api_version=conn.api_version,
        external_organization_hint=conn.external_organization_hint,
        last_health_at=conn.last_health_at,
        last_sync_at=conn.last_sync_at,
        last_error=conn.last_error,
        capabilities=conn.capabilities or {},
        has_credential=cred is not None,
        token_hint=cred.token_hint if cred else None,
        metric_codes=list(meta.get("metric_codes") or []),
    )


def _get_connection(
    db: Session,
    connection_id: uuid.UUID,
    principal: AuthPrincipal,
) -> ConnectorConnection:
    conn = db.get(ConnectorConnection, connection_id)
    if conn is None or conn.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Connector connection not found")
    return conn


@router.get("", response_model=ConnectorListResponse)
def list_connectors(
    db: DbSession,
    principal: CurrentPrincipal,
) -> ConnectorListResponse:
    settings = get_settings()
    catalog = [
        {
            "product_key": key,
            "display_name": meta["display_name"],
            "default_base_url": default_base_url(key),
            "metric_codes": meta["metric_codes"],
            "summary_paths": meta["summary_paths"],
        }
        for key, meta in PRODUCT_CATALOG.items()
    ]
    if not settings.connectors_enabled:
        return ConnectorListResponse(
            enabled=False, items=[], total=0, catalog=catalog
        )

    rows = db.scalars(
        select(ConnectorConnection)
        .where(ConnectorConnection.organization_id == principal.organization_id)
        .order_by(ConnectorConnection.product_key)
    ).all()
    items = [_serialize(c, db) for c in rows]
    return ConnectorListResponse(
        enabled=True, items=items, total=len(items), catalog=catalog
    )


@router.get("/{connection_id}", response_model=ConnectorConnectionOut)
def get_connector(
    connection_id: uuid.UUID,
    db: DbSession,
    principal: CurrentPrincipal,
) -> ConnectorConnectionOut:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)
    return _serialize(conn, db)


@router.post("", response_model=ConnectorConnectionOut, status_code=201)
def create_connector(
    body: ConnectorCreateRequest,
    db: DbSession,
    user: CurrentUser,
    principal: AuthPrincipal = RequireAdmin,
) -> ConnectorConnectionOut:
    _require_connectors_enabled()
    if body.product_key not in PRODUCT_CATALOG:
        raise AppError(
            400,
            "invalid_product",
            f"Unknown product_key. Allowed: {', '.join(PRODUCT_CATALOG)}",
        )
    existing = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.organization_id == principal.organization_id,
            ConnectorConnection.product_key == body.product_key,
        )
    )
    if existing is not None:
        raise AppError(
            409,
            "already_exists",
            f"Connection for {body.product_key} already exists",
        )

    raw_url = body.base_url or default_base_url(body.product_key)
    try:
        base_url = assert_base_url_allowed(raw_url)
    except ConnectorHttpError as exc:
        raise AppError(400, exc.code, exc.message, details=exc.details) from exc

    conn = ConnectorConnection(
        id=uuid.uuid4(),
        organization_id=principal.organization_id,
        product_key=body.product_key,
        display_name=body.display_name or product_display_name(body.product_key),
        base_url=base_url,
        status=ConnectorStatus.DISCONNECTED.value,
        external_organization_hint=body.external_organization_hint,
        capabilities={},
        config={},
    )
    db.add(conn)
    _audit(
        db,
        org_id=principal.organization_id,
        actor_id=user.id,
        action="connector.create",
        entity_id=conn.id,
        details={"product_key": body.product_key, "base_url": base_url},
    )
    db.commit()
    db.refresh(conn)
    return _serialize(conn, db)


@router.post("/{connection_id}/connect", response_model=ConnectorConnectionOut)
def connect_connector(
    connection_id: uuid.UUID,
    body: ConnectorConnectRequest,
    db: DbSession,
    user: CurrentUser,
    principal: AuthPrincipal = RequireAdmin,
) -> ConnectorConnectionOut:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)

    if body.base_url:
        try:
            conn.base_url = assert_base_url_allowed(body.base_url)
        except ConnectorHttpError as exc:
            raise AppError(400, exc.code, exc.message, details=exc.details) from exc

    if body.external_organization_hint is not None:
        conn.external_organization_hint = body.external_organization_hint

    ciphertext = encrypt_secret(body.api_token)
    hint = token_hint(body.api_token)
    cred = db.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == conn.id
        )
    )
    if cred is None:
        cred = ConnectorCredential(
            id=uuid.uuid4(),
            organization_id=principal.organization_id,
            connection_id=conn.id,
            key_id="v1",
            ciphertext=ciphertext,
            token_hint=hint,
        )
        db.add(cred)
    else:
        cred.ciphertext = ciphertext
        cred.token_hint = hint
        cred.key_id = "v1"

    health = run_health_probe(db, conn)
    if health["ok"]:
        conn.status = ConnectorStatus.CONNECTED.value
    else:
        conn.status = ConnectorStatus.ERROR.value

    _audit(
        db,
        org_id=principal.organization_id,
        actor_id=user.id,
        action="connector.connect",
        entity_id=conn.id,
        details={
            "product_key": conn.product_key,
            "health_ok": health["ok"],
            "token_hint": hint,
        },
    )
    db.commit()
    db.refresh(conn)
    return _serialize(conn, db)


@router.post("/{connection_id}/disconnect", response_model=ConnectorConnectionOut)
def disconnect_connector(
    connection_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    principal: AuthPrincipal = RequireAdmin,
) -> ConnectorConnectionOut:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)
    cred = db.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == conn.id
        )
    )
    if cred is not None:
        db.delete(cred)
    conn.status = ConnectorStatus.DISCONNECTED.value
    conn.last_error = None
    _audit(
        db,
        org_id=principal.organization_id,
        actor_id=user.id,
        action="connector.disconnect",
        entity_id=conn.id,
        details={"product_key": conn.product_key},
    )
    db.commit()
    db.refresh(conn)
    return _serialize(conn, db)


@router.post("/{connection_id}/health", response_model=ConnectorHealthResponse)
def health_connector(
    connection_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    principal: RequireMutator,
) -> ConnectorHealthResponse:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)
    result = run_health_probe(db, conn)
    _audit(
        db,
        org_id=user.organization_id,
        actor_id=user.id,
        action="connector.health",
        entity_id=conn.id,
        details={"ok": result["ok"], "status": result.get("status")},
    )
    db.commit()
    return ConnectorHealthResponse(
        connection_id=conn.id,
        ok=bool(result["ok"]),
        status=str(result.get("status") or conn.status),
        api_version=result.get("api_version"),
        http_status=result.get("http_status"),
        body=result.get("body") or {},
        error=result.get("error"),
    )


@router.post("/{connection_id}/sync", response_model=ConnectorSyncRunOut)
def sync_connector(
    connection_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    principal: RequireMutator,
) -> ConnectorSyncRunOut:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)
    cred = db.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == conn.id
        )
    )
    if cred is None:
        raise AppError(400, "not_connected", "Connect with an API token before syncing")

    run = run_sync(db, conn)
    _audit(
        db,
        org_id=user.organization_id,
        actor_id=user.id,
        action="connector.sync",
        entity_id=conn.id,
        details={
            "sync_run_id": str(run.id),
            "status": run.status,
            "rows_written": run.rows_written,
            "partial": run.partial,
            "missing_codes": run.missing_codes,
        },
    )
    db.commit()
    db.refresh(run)
    return ConnectorSyncRunOut(
        id=run.id,
        connection_id=run.connection_id,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        rows_written=run.rows_written,
        partial=run.partial,
        missing_codes=run.missing_codes or [],
        http_statuses=run.http_statuses or {},
        error_message=run.error_message,
        summary=run.summary or {},
    )


@router.get("/{connection_id}/sync-runs", response_model=ConnectorSyncRunsResponse)
def list_sync_runs(
    connection_id: uuid.UUID,
    db: DbSession,
    principal: CurrentPrincipal,
) -> ConnectorSyncRunsResponse:
    _require_connectors_enabled()
    conn = _get_connection(db, connection_id, principal)
    rows = db.scalars(
        select(ConnectorSyncRun)
        .where(
            ConnectorSyncRun.connection_id == conn.id,
            ConnectorSyncRun.organization_id == principal.organization_id,
        )
        .order_by(ConnectorSyncRun.started_at.desc())
        .limit(50)
    ).all()
    items = [
        ConnectorSyncRunOut(
            id=r.id,
            connection_id=r.connection_id,
            status=r.status,
            started_at=r.started_at,
            finished_at=r.finished_at,
            rows_written=r.rows_written,
            partial=r.partial,
            missing_codes=r.missing_codes or [],
            http_statuses=r.http_statuses or {},
            error_message=r.error_message,
            summary=r.summary or {},
        )
        for r in rows
    ]
    return ConnectorSyncRunsResponse(items=items, total=len(items))
