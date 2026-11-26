"""Metrics + metric-definitions API — compute, drill, export (Milestone 2)."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date

from pydantic import BaseModel
from sqlalchemy import select

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.core.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models import MetricDefinition
from app.services.kpi_engine import (
    METRIC_SOURCES,
    compute_all_kpis,
    compute_kpi,
    dimension_breakdown,
    drill_rows,
    metric_trend,
    service_funnel,
)
from app.services.seed_math import SEED_MONTHS, month_end

router = APIRouter()
definitions_router = APIRouter()


class MetricDefinitionOut(BaseModel):
    id: str
    organization_id: str
    code: str
    name: str
    description: str | None
    formula: str
    source_fields: list
    unit: str
    caveats: str | None
    refresh_cadence: str
    is_active: bool


class MetricDefinitionListResponse(BaseModel):
    items: list[MetricDefinitionOut]
    page: int
    page_size: int
    total: int


class MetricValueOut(BaseModel):
    code: str
    name: str
    value: float
    unit: str
    formula: str
    source_fields: list
    caveats: str | None
    period_start: str
    period_end: str
    row_count: int
    metric_definition_id: str


class MetricsComputeResponse(BaseModel):
    period_start: str
    period_end: str
    items: list[MetricValueOut]


class DrillRowOut(BaseModel):
    id: str
    period_date: str
    dimension_key: str
    dimensions: dict
    measures: dict


class DrillResponse(BaseModel):
    metric_code: str
    dataset_name: str | None
    period_start: str
    period_end: str
    items: list[DrillRowOut]
    page: int
    page_size: int
    total: int


def _def_out(m: MetricDefinition) -> MetricDefinitionOut:
    return MetricDefinitionOut(
        id=str(m.id),
        organization_id=str(m.organization_id),
        code=m.code,
        name=m.name,
        description=m.description,
        formula=m.formula,
        source_fields=list(m.source_fields or []),
        unit=m.unit,
        caveats=m.caveats,
        refresh_cadence=m.refresh_cadence,
        is_active=m.is_active,
    )


def _default_range() -> tuple[date, date]:
    start = SEED_MONTHS[0]
    end = month_end(SEED_MONTHS[-1])
    return start, end


def _parse_range(
    start_date: date | None,
    end_date: date | None,
) -> tuple[date, date]:
    default_start, default_end = _default_range()
    start = start_date or default_start
    end = end_date or default_end
    if end < start:
        raise AppError(400, "invalid_range", "end_date must be on or after start_date")
    return start, end


def _value_out(result) -> MetricValueOut:
    return MetricValueOut(
        code=result.code,
        name=result.name,
        value=float(result.value),
        unit=result.unit,
        formula=result.formula,
        source_fields=list(result.source_fields),
        caveats=result.caveats,
        period_start=result.period_start.isoformat(),
        period_end=result.period_end.isoformat(),
        row_count=result.row_count,
        metric_definition_id=result.metric_definition_id,
    )


@router.get("", response_model=MetricsComputeResponse)
def list_metric_values(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
    codes: str | None = Query(
        None, description="Comma-separated metric codes; default all"
    ),
) -> MetricsComputeResponse:
    start, end = _parse_range(start_date, end_date)
    code_list = (
        [c.strip() for c in codes.split(",") if c.strip()]
        if codes
        else list(METRIC_SOURCES.keys())
    )
    items: list[MetricValueOut] = []
    for code in code_list:
        result = compute_kpi(db, principal.organization_id, code, start, end)
        if result is not None:
            items.append(_value_out(result))
    return MetricsComputeResponse(
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        items=items,
    )


@router.get("/export.csv")
def export_metrics_csv(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> StreamingResponse:
    start, end = _parse_range(start_date, end_date)
    results = compute_all_kpis(db, principal.organization_id, start, end)
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "code",
            "name",
            "value",
            "unit",
            "formula",
            "period_start",
            "period_end",
            "caveats",
        ],
    )
    writer.writeheader()
    for r in results:
        writer.writerow(
            {
                "code": r.code,
                "name": r.name,
                "value": str(r.value),
                "unit": r.unit,
                "formula": r.formula,
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "caveats": r.caveats or "",
            }
        )
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="metrics.csv"'},
    )


class TrendPointOut(BaseModel):
    period: str
    value: float
    row_count: int


class TrendResponse(BaseModel):
    metric_code: str
    period_start: str
    period_end: str
    series: list[TrendPointOut]


class BreakdownItemOut(BaseModel):
    dimension: str
    value: float
    row_count: int


class BreakdownResponse(BaseModel):
    metric_code: str
    period_start: str
    period_end: str
    items: list[BreakdownItemOut]


class FunnelStageOut(BaseModel):
    stage: str
    value: float


class FunnelResponse(BaseModel):
    period_start: str
    period_end: str
    items: list[FunnelStageOut]


@router.get("/charts/funnel", response_model=FunnelResponse)
def chart_funnel(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> FunnelResponse:
    start, end = _parse_range(start_date, end_date)
    items = service_funnel(db, principal.organization_id, start, end)
    return FunnelResponse(
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        items=[FunnelStageOut(**x) for x in items],
    )


@router.get("/{code}/trend", response_model=TrendResponse)
def metric_trend_endpoint(
    code: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> TrendResponse:
    if code not in METRIC_SOURCES:
        raise AppError(404, "not_found", "Metric not found")
    start, end = _parse_range(start_date, end_date)
    series = metric_trend(db, principal.organization_id, code, start, end)
    return TrendResponse(
        metric_code=code,
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        series=[TrendPointOut(**p) for p in series],
    )


@router.get("/{code}/breakdown", response_model=BreakdownResponse)
def metric_breakdown_endpoint(
    code: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(10, ge=1, le=50),
) -> BreakdownResponse:
    if code not in METRIC_SOURCES:
        raise AppError(404, "not_found", "Metric not found")
    start, end = _parse_range(start_date, end_date)
    items = dimension_breakdown(
        db, principal.organization_id, code, start, end, limit=limit
    )
    return BreakdownResponse(
        metric_code=code,
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        items=[BreakdownItemOut(**x) for x in items],
    )


@router.get("/{code}/drill", response_model=DrillResponse)
def drill_metric(
    code: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> DrillResponse:
    if code not in METRIC_SOURCES:
        raise AppError(404, "not_found", "Metric not found")
    start, end = _parse_range(start_date, end_date)
    items, total, dataset_name = drill_rows(
        db,
        principal.organization_id,
        code,
        start,
        end,
        page=page,
        page_size=page_size,
    )
    return DrillResponse(
        metric_code=code,
        dataset_name=dataset_name,
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        items=[DrillRowOut(**row) for row in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@definitions_router.get("", response_model=MetricDefinitionListResponse)
def list_metric_definitions(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> MetricDefinitionListResponse:
    stmt = (
        select(MetricDefinition)
        .where(
            MetricDefinition.organization_id == principal.organization_id,
            MetricDefinition.is_active.is_(True),
        )
        .order_by(MetricDefinition.code)
    )
    rows = list(db.scalars(stmt).all())
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return MetricDefinitionListResponse(
        items=[_def_out(m) for m in page_rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@definitions_router.get("/{metric_id}", response_model=MetricDefinitionOut)
def get_metric_definition(
    metric_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
) -> MetricDefinitionOut:
    try:
        mid = uuid.UUID(metric_id)
    except ValueError:
        # allow lookup by code
        metric = db.scalar(
            select(MetricDefinition).where(
                MetricDefinition.organization_id == principal.organization_id,
                MetricDefinition.code == metric_id,
            )
        )
    else:
        metric = db.get(MetricDefinition, mid)
    if metric is None or metric.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Metric definition not found")
    return _def_out(metric)
