"""Deterministic KPI calculation from dataset rows."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Dataset, DatasetRow, MetricDefinition
from app.services.connectors.registry import CONNECTOR_DATASET_FOR_METRIC

# Metric code → (dataset name, aggregation strategy)
METRIC_SOURCES: dict[str, dict[str, Any]] = {
    "revenue": {
        "dataset": "Sales Orders",
        "mode": "sum",
        "field": "revenue",
        "drill_fields": ["revenue", "units", "cogs"],
    },
    "expenses": {
        "dataset": "Operating Expenses",
        "mode": "sum",
        "field": "amount",
        "drill_fields": ["amount"],
    },
    "gross_margin": {
        "dataset": "Sales Orders",
        "mode": "margin",
        "num_field": "revenue",
        "cost_field": "cogs",
        "drill_fields": ["revenue", "cogs"],
    },
    "receivables": {
        "dataset": "Invoices AR/AP",
        "mode": "last_sum",
        "field": "receivables",
        "drill_fields": ["receivables", "payables"],
    },
    "inventory_value": {
        "dataset": "Inventory Valuation",
        "mode": "last_sum",
        "field": "on_hand_value",
        "drill_fields": ["on_hand_value", "sku_count"],
    },
    "service_completion_rate": {
        "dataset": "Service Jobs",
        "mode": "ratio",
        "num_field": "completed",
        "den_field": "opened",
        "drill_fields": ["completed", "opened", "cancelled"],
    },
}


@dataclass(frozen=True)
class MetricResult:
    code: str
    name: str
    value: Decimal
    unit: str
    formula: str
    source_fields: list[Any]
    caveats: str | None
    period_start: date
    period_end: date
    row_count: int
    metric_definition_id: str


def _to_decimal(raw: Any) -> Decimal:
    if raw is None:
        return Decimal("0")
    return Decimal(str(raw))


def _quantize(code: str, value: Decimal) -> Decimal:
    if code in {"gross_margin", "service_completion_rate"}:
        return value.quantize(Decimal("0.0001"))
    return value.quantize(Decimal("0.01"))


def resolve_dataset_name(metric_code: str, seed_dataset_name: str) -> str:
    """Prefer verified connector dataset when connectors are enabled."""
    settings = get_settings()
    if not settings.connectors_enabled or not settings.connector_prefer_synced:
        return seed_dataset_name
    return CONNECTOR_DATASET_FOR_METRIC.get(metric_code, seed_dataset_name)


def load_dataset_rows(
    db: Session,
    organization_id: uuid.UUID,
    dataset_name: str,
    start: date,
    end: date,
    *,
    fallback_name: str | None = None,
) -> list[DatasetRow]:
    """Load org-scoped dataset rows for a period (used by KPI + AI tools).

    When a preferred connector dataset has no rows in-range, falls back to the
    seed/CSV dataset name so demos never invent figures.
    """
    rows, _used = load_dataset_rows_with_source(
        db,
        organization_id,
        dataset_name,
        start,
        end,
        fallback_name=fallback_name,
    )
    return rows


def load_dataset_rows_with_source(
    db: Session,
    organization_id: uuid.UUID,
    dataset_name: str,
    start: date,
    end: date,
    *,
    fallback_name: str | None = None,
) -> tuple[list[DatasetRow], str]:
    """Like load_dataset_rows but also returns the dataset name that supplied rows."""

    def _rows_for(name: str) -> list[DatasetRow]:
        dataset = db.scalar(
            select(Dataset).where(
                Dataset.organization_id == organization_id,
                Dataset.name == name,
                Dataset.is_archived.is_(False),
            )
        )
        if dataset is None:
            return []
        return list(
            db.scalars(
                select(DatasetRow)
                .where(
                    DatasetRow.organization_id == organization_id,
                    DatasetRow.dataset_id == dataset.id,
                    DatasetRow.period_date >= start,
                    DatasetRow.period_date <= end,
                )
                .order_by(DatasetRow.period_date, DatasetRow.dimension_key)
            ).all()
        )

    rows = _rows_for(dataset_name)
    if rows:
        return rows, dataset_name
    if fallback_name and fallback_name != dataset_name:
        fallback_rows = _rows_for(fallback_name)
        return fallback_rows, fallback_name
    return [], dataset_name


# Back-compat alias for internal callers
_load_rows = load_dataset_rows


def compute_metric_value(rows: list[DatasetRow], code: str) -> tuple[Decimal, int]:
    """Pure computation from in-memory rows (testable without DB)."""
    if not rows:
        return Decimal("0"), 0

    meta = METRIC_SOURCES[code]
    mode = meta["mode"]

    if mode == "sum":
        total = sum((_to_decimal(r.measures.get(meta["field"])) for r in rows), Decimal("0"))
        return _quantize(code, total), len(rows)

    if mode == "last_sum":
        last_period = max(r.period_date for r in rows)
        subset = [r for r in rows if r.period_date == last_period]
        total = sum((_to_decimal(r.measures.get(meta["field"])) for r in subset), Decimal("0"))
        return _quantize(code, total), len(subset)

    if mode == "margin":
        revenue = sum((_to_decimal(r.measures.get(meta["num_field"])) for r in rows), Decimal("0"))
        cogs = sum((_to_decimal(r.measures.get(meta["cost_field"])) for r in rows), Decimal("0"))
        if revenue == 0:
            return Decimal("0.0000"), len(rows)
        return _quantize(code, (revenue - cogs) / revenue), len(rows)

    if mode == "ratio":
        num = sum((_to_decimal(r.measures.get(meta["num_field"])) for r in rows), Decimal("0"))
        den = sum((_to_decimal(r.measures.get(meta["den_field"])) for r in rows), Decimal("0"))
        if den == 0:
            return Decimal("0.0000"), len(rows)
        return _quantize(code, num / den), len(rows)

    raise ValueError(f"Unknown aggregation mode for {code}")


def compute_kpi(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    start: date,
    end: date,
) -> MetricResult | None:
    definition = db.scalar(
        select(MetricDefinition).where(
            MetricDefinition.organization_id == organization_id,
            MetricDefinition.code == code,
            MetricDefinition.is_active.is_(True),
        )
    )
    if definition is None or code not in METRIC_SOURCES:
        return None

    seed_name = METRIC_SOURCES[code]["dataset"]
    preferred = resolve_dataset_name(code, seed_name)
    rows, used_name = load_dataset_rows_with_source(
        db,
        organization_id,
        preferred,
        start,
        end,
        fallback_name=seed_name,
    )
    value, row_count = compute_metric_value(rows, code)
    caveats = definition.caveats
    if (
        used_name == preferred
        and preferred != seed_name
        and rows
        and any((r.dimensions or {}).get("source_product") for r in rows)
    ):
        source_product = next(
            (
                str((r.dimensions or {}).get("source_product"))
                for r in rows
                if (r.dimensions or {}).get("source_product")
            ),
            None,
        )
        synced = next(
            (
                str((r.dimensions or {}).get("last_synced_at"))
                for r in rows
                if (r.dimensions or {}).get("last_synced_at")
            ),
            None,
        )
        extra = f"Source: {source_product}"
        if synced:
            extra += f"; last_synced_at={synced}"
        caveats = f"{caveats} | {extra}" if caveats else extra
    return MetricResult(
        code=definition.code,
        name=definition.name,
        value=value,
        unit=definition.unit,
        formula=definition.formula,
        source_fields=list(definition.source_fields or []),
        caveats=caveats,
        period_start=start,
        period_end=end,
        row_count=row_count,
        metric_definition_id=str(definition.id),
    )


def compute_all_kpis(
    db: Session,
    organization_id: uuid.UUID,
    start: date,
    end: date,
) -> list[MetricResult]:
    results: list[MetricResult] = []
    for code in METRIC_SOURCES:
        result = compute_kpi(db, organization_id, code, start, end)
        if result is not None:
            results.append(result)
    return results


def drill_rows(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    start: date,
    end: date,
    *,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[dict[str, Any]], int, str | None]:
    """Return underlying dataset rows for a KPI, paginated."""
    if code not in METRIC_SOURCES:
        return [], 0, None
    meta = METRIC_SOURCES[code]
    seed_name = meta["dataset"]
    preferred = resolve_dataset_name(code, seed_name)
    rows, used_name = load_dataset_rows_with_source(
        db, organization_id, preferred, start, end, fallback_name=seed_name
    )
    if meta["mode"] == "last_sum" and rows:
        last_period = max(r.period_date for r in rows)
        rows = [r for r in rows if r.period_date == last_period]

    total = len(rows)
    start_idx = (page - 1) * page_size
    page_rows = rows[start_idx : start_idx + page_size]
    items = [
        {
            "id": str(r.id),
            "period_date": r.period_date.isoformat(),
            "dimension_key": r.dimension_key,
            "dimensions": r.dimensions,
            "measures": r.measures,
        }
        for r in page_rows
    ]
    return items, total, used_name


def metric_trend(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    """Monthly series for a metric (deterministic, for charts)."""
    if code not in METRIC_SOURCES:
        return []
    meta = METRIC_SOURCES[code]
    seed_name = meta["dataset"]
    preferred = resolve_dataset_name(code, seed_name)
    rows = _load_rows(
        db, organization_id, preferred, start, end, fallback_name=seed_name
    )
    if not rows:
        return []
    by_period: dict[date, list[DatasetRow]] = {}
    for r in rows:
        by_period.setdefault(r.period_date, []).append(r)
    series: list[dict[str, Any]] = []
    for period in sorted(by_period.keys()):
        value, row_count = compute_metric_value(by_period[period], code)
        series.append(
            {
                "period": period.isoformat(),
                "value": float(value),
                "row_count": row_count,
            }
        )
    return series


def dimension_breakdown(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    start: date,
    end: date,
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Aggregate metric by dimension_key for category / top-N charts."""
    if code not in METRIC_SOURCES:
        return []
    meta = METRIC_SOURCES[code]
    seed_name = meta["dataset"]
    preferred = resolve_dataset_name(code, seed_name)
    rows = _load_rows(
        db, organization_id, preferred, start, end, fallback_name=seed_name
    )
    if meta["mode"] == "last_sum" and rows:
        last_period = max(r.period_date for r in rows)
        rows = [r for r in rows if r.period_date == last_period]
    if not rows:
        return []

    by_dim: dict[str, list[DatasetRow]] = {}
    for r in rows:
        by_dim.setdefault(r.dimension_key or "all", []).append(r)

    items: list[dict[str, Any]] = []
    for dim, dim_rows in by_dim.items():
        value, row_count = compute_metric_value(dim_rows, code)
        items.append(
            {
                "dimension": dim,
                "value": float(value),
                "row_count": row_count,
            }
        )
    items.sort(key=lambda x: x["value"], reverse=True)
    return items[: max(1, limit)]


def service_funnel(
    db: Session,
    organization_id: uuid.UUID,
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    """Simple service-ops funnel from Service Jobs measures (opened → completed)."""
    preferred = resolve_dataset_name("service_completion_rate", "Service Jobs")
    rows = _load_rows(
        db,
        organization_id,
        preferred,
        start,
        end,
        fallback_name="Service Jobs",
    )
    if not rows:
        return []
    opened = sum((_to_decimal(r.measures.get("opened")) for r in rows), Decimal("0"))
    completed = sum(
        (_to_decimal(r.measures.get("completed")) for r in rows), Decimal("0")
    )
    cancelled = sum(
        (_to_decimal(r.measures.get("cancelled")) for r in rows), Decimal("0")
    )
    return [
        {"stage": "Opened", "value": float(opened)},
        {"stage": "Completed", "value": float(completed)},
        {"stage": "Cancelled", "value": float(cancelled)},
    ]
