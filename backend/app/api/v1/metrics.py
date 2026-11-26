"""Metrics API — Milestone 1 org-scoped definitions; KPI engine is Milestone 2+."""

from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy import select

from fastapi import APIRouter, Query

from app.core.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models import MetricDefinition
from app.schemas.common import ComingSoonResponse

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


@router.get("", response_model=ComingSoonResponse)
def list_metric_values() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Computed metric values are Coming Soon (Milestone 2).",
        group="metrics",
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
        items=[
            MetricDefinitionOut(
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
            for m in page_rows
        ],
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
    metric = db.get(MetricDefinition, metric_id)
    if metric is None or metric.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Metric definition not found")
    return MetricDefinitionOut(
        id=str(metric.id),
        organization_id=str(metric.organization_id),
        code=metric.code,
        name=metric.name,
        description=metric.description,
        formula=metric.formula,
        source_fields=list(metric.source_fields or []),
        unit=metric.unit,
        caveats=metric.caveats,
        refresh_cadence=metric.refresh_cadence,
        is_active=metric.is_active,
    )
