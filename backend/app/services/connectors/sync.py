"""Sync sibling connector summaries into local connector datasets with provenance."""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    ConnectorConnection,
    ConnectorCredential,
    ConnectorStatus,
    ConnectorSyncRun,
    ConnectorSyncStatus,
    DataSource,
    DataSourceKind,
    Dataset,
    DatasetRow,
)
from app.services.connectors.adapters import normalize_summary
from app.services.connectors.client import (
    ConnectorHttpError,
    fetch_summary,
    probe_health,
)
from app.services.connectors.registry import PRODUCT_CATALOG
from app.services.credential_vault import decrypt_secret

logger = logging.getLogger("business_insights.connectors")


def _log_sync_outcome(
    connection: ConnectorConnection,
    run: ConnectorSyncRun,
) -> None:
    """Structured sync log — never includes tokens or ciphertext."""
    logger.info(
        "connector_sync outcome=%s product=%s connection_id=%s org_id=%s "
        "rows_written=%s partial=%s missing_codes=%s error=%s",
        run.status,
        connection.product_key,
        str(connection.id),
        str(connection.organization_id),
        run.rows_written,
        run.partial,
        list(run.missing_codes or []),
        (run.error_message or "")[:200] or None,
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _load_token(db: Session, connection: ConnectorConnection) -> str | None:
    cred = db.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == connection.id,
            ConnectorCredential.organization_id == connection.organization_id,
        )
    )
    if cred is None:
        return None
    return decrypt_secret(cred.ciphertext)


def run_health_probe(
    db: Session,
    connection: ConnectorConnection,
    *,
    client: Any = None,
) -> dict[str, Any]:
    token = _load_token(db, connection)
    now = _utcnow()
    try:
        result = probe_health(
            connection.base_url,
            token=token,
            external_org_hint=connection.external_organization_hint,
            client=client,
        )
        body = result.body or {}
        connection.status = ConnectorStatus.CONNECTED.value
        connection.last_health_at = now
        connection.last_error = None
        connection.api_version = str(
            body.get("api_version") or body.get("version") or "insights-connector/v1"
        )
        caps = dict(connection.capabilities or {})
        caps["health"] = {
            "product": body.get("product"),
            "status": body.get("status"),
            "generated_at": body.get("generated_at"),
        }
        connection.capabilities = caps
        db.flush()
        return {
            "ok": True,
            "status": connection.status,
            "api_version": connection.api_version,
            "http_status": result.status_code,
            "body": {
                k: body.get(k)
                for k in ("status", "product", "api_version", "organization_id", "generated_at")
                if k in body
            },
        }
    except ConnectorHttpError as exc:
        connection.status = (
            ConnectorStatus.DEGRADED.value
            if connection.status == ConnectorStatus.CONNECTED.value
            else ConnectorStatus.ERROR.value
        )
        connection.last_health_at = now
        connection.last_error = exc.message
        db.flush()
        return {
            "ok": False,
            "status": connection.status,
            "error": {"code": exc.code, "message": exc.message},
            "http_status": exc.status_code,
        }


def _upsert_connector_dataset(
    db: Session,
    connection: ConnectorConnection,
    *,
    dataset_name: str,
    schema_fields: list[str],
    rows: list[dict[str, Any]],
) -> int:
    """Replace rows for a connector-backed dataset; returns rows written."""
    org_id = connection.organization_id
    # Filter in Python — JSON path operators differ across Postgres/SQLite.
    source = None
    sources = db.scalars(
        select(DataSource).where(
            DataSource.organization_id == org_id,
            DataSource.kind == DataSourceKind.CONNECTOR.value,
        )
    ).all()
    for candidate in sources:
        cfg = candidate.config or {}
        if str(cfg.get("connection_id")) == str(connection.id):
            source = candidate
            break

    if source is None:
        source = DataSource(
            id=uuid.uuid4(),
            organization_id=org_id,
            name=f"Connector · {connection.display_name}",
            kind=DataSourceKind.CONNECTOR.value,
            description=f"Synced from {connection.product_key}",
            config={
                "connection_id": str(connection.id),
                "product_key": connection.product_key,
                "source_product": connection.product_key,
            },
        )
        db.add(source)
        db.flush()

    dataset = db.scalar(
        select(Dataset).where(
            Dataset.organization_id == org_id,
            Dataset.data_source_id == source.id,
            Dataset.name == dataset_name,
            Dataset.is_archived.is_(False),
        )
    )
    if dataset is None:
        # Also match by name alone under any connector source for this org
        dataset = db.scalar(
            select(Dataset)
            .join(DataSource, Dataset.data_source_id == DataSource.id)
            .where(
                Dataset.organization_id == org_id,
                Dataset.name == dataset_name,
                DataSource.kind == DataSourceKind.CONNECTOR.value,
                Dataset.is_archived.is_(False),
            )
        )
    if dataset is None:
        dataset = Dataset(
            id=uuid.uuid4(),
            organization_id=org_id,
            data_source_id=source.id,
            name=dataset_name,
            description=(
                f"Verified sync from {connection.product_key}. "
                f"last_synced_at updates on each successful sync."
            ),
            schema_fields=schema_fields,
            row_count=0,
            is_archived=False,
        )
        db.add(dataset)
        db.flush()
    else:
        dataset.data_source_id = source.id
        dataset.schema_fields = schema_fields
        dataset.description = (
            f"Verified sync from {connection.product_key}. "
            f"last_synced_at={_utcnow().isoformat()}"
        )

    db.execute(
        delete(DatasetRow).where(
            DatasetRow.dataset_id == dataset.id,
            DatasetRow.organization_id == org_id,
        )
    )
    written = 0
    for row in rows:
        period = row["period_date"]
        if isinstance(period, str):
            period = date.fromisoformat(period)
        dimensions = dict(row.get("dimensions") or {})
        dimensions.setdefault("source_product", connection.product_key)
        dimensions["last_synced_at"] = _utcnow().isoformat()
        dimensions["connection_id"] = str(connection.id)
        db.add(
            DatasetRow(
                id=uuid.uuid4(),
                organization_id=org_id,
                dataset_id=dataset.id,
                period_date=period,
                dimension_key=row.get("dimension_key") or "synced",
                dimensions=dimensions,
                measures=dict(row.get("measures") or {}),
            )
        )
        written += 1
    dataset.row_count = written
    db.flush()
    return written


def run_sync(
    db: Session,
    connection: ConnectorConnection,
    *,
    client: Any = None,
) -> ConnectorSyncRun:
    meta = PRODUCT_CATALOG.get(connection.product_key)
    if meta is None:
        raise ValueError(f"Unknown product_key: {connection.product_key}")

    run = ConnectorSyncRun(
        id=uuid.uuid4(),
        organization_id=connection.organization_id,
        connection_id=connection.id,
        status=ConnectorSyncStatus.RUNNING.value,
        started_at=_utcnow(),
        rows_written=0,
        http_statuses={},
        partial=False,
        missing_codes=[],
        summary={},
    )
    db.add(run)
    db.flush()

    token = _load_token(db, connection)
    http_statuses: dict[str, Any] = {}

    try:
        health = probe_health(
            connection.base_url,
            token=token,
            external_org_hint=connection.external_organization_hint,
            client=client,
        )
        http_statuses["health"] = health.status_code
        connection.last_health_at = _utcnow()
        connection.api_version = str(
            (health.body or {}).get("api_version") or "insights-connector/v1"
        )

        summary_result, attempts = fetch_summary(
            connection.base_url,
            list(meta["summary_paths"]),
            token=token,
            external_org_hint=connection.external_organization_hint,
            client=client,
        )
        http_statuses["summary_attempts"] = attempts
        http_statuses["summary"] = summary_result.status_code

        payload = summary_result.body or {}
        plan = normalize_summary(connection.product_key, payload)
        rows_written = 0
        for ds in plan["datasets"]:
            rows_written += _upsert_connector_dataset(
                db,
                connection,
                dataset_name=ds["name"],
                schema_fields=ds["schema_fields"],
                rows=ds["rows"],
            )

        partial = bool(plan["partial"] or summary_result.partial)
        missing = list(plan["missing_codes"])
        run.rows_written = rows_written
        run.partial = partial
        run.missing_codes = missing
        run.http_statuses = http_statuses
        run.finished_at = _utcnow()
        run.summary = {
            "metrics_found": plan["metrics_found"],
            "period_date": plan["period_date"],
            "source_product": connection.product_key,
            "api_version": connection.api_version,
            "datasets": [d["name"] for d in plan["datasets"]],
        }

        if rows_written == 0:
            run.status = ConnectorSyncStatus.FAILED.value
            run.error_message = "No verified metrics found in sibling summary"
            connection.status = ConnectorStatus.DEGRADED.value
            connection.last_error = run.error_message
        elif partial:
            run.status = ConnectorSyncStatus.PARTIAL.value
            connection.status = ConnectorStatus.DEGRADED.value
            connection.last_error = f"Partial sync; missing: {', '.join(missing)}"
            connection.last_sync_at = run.finished_at
        else:
            run.status = ConnectorSyncStatus.SUCCEEDED.value
            connection.status = ConnectorStatus.CONNECTED.value
            connection.last_error = None
            connection.last_sync_at = run.finished_at

        caps = dict(connection.capabilities or {})
        caps["last_sync"] = run.summary
        connection.capabilities = caps
        db.flush()
        _log_sync_outcome(connection, run)
        return run

    except ConnectorHttpError as exc:
        run.status = ConnectorSyncStatus.FAILED.value
        run.finished_at = _utcnow()
        run.error_message = exc.message
        run.http_statuses = {
            **http_statuses,
            "error": {"code": exc.code, "status": exc.status_code},
        }
        run.partial = True
        connection.status = ConnectorStatus.ERROR.value
        connection.last_error = exc.message
        db.flush()
        _log_sync_outcome(connection, run)
        return run
