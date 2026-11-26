"""Dashboards API — executive KPI board with date range (Milestone 2)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select

from fastapi import APIRouter, Query

from app.core.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models import Dashboard, DashboardWidget
from app.services.kpi_engine import compute_kpi
from app.services.seed_math import SEED_MONTHS, month_end

router = APIRouter()
widgets_router = APIRouter()


class WidgetOut(BaseModel):
    id: str
    title: str
    widget_type: str
    position: int
    is_visible: bool
    metric_code: str | None
    metric_definition_id: str | None
    value: float | None = None
    unit: str | None = None
    formula: str | None = None
    source_fields: list | None = None
    caveats: str | None = None
    row_count: int | None = None


class DashboardOut(BaseModel):
    id: str
    name: str
    description: str | None
    default_date_range_days: int
    is_default: bool
    layout: dict[str, Any]
    period_start: str
    period_end: str
    widgets: list[WidgetOut]


class DashboardListResponse(BaseModel):
    items: list[DashboardOut]
    page: int
    page_size: int
    total: int


def _resolve_range(
    dashboard: Dashboard,
    start_date: date | None,
    end_date: date | None,
) -> tuple[date, date]:
    if start_date and end_date:
        if end_date < start_date:
            raise AppError(400, "invalid_range", "end_date must be on or after start_date")
        return start_date, end_date
    # Default: trailing N days within seeded window, or full seed
    seed_start, seed_end = SEED_MONTHS[0], month_end(SEED_MONTHS[-1])
    if end_date is None:
        end_date = seed_end
    if start_date is None:
        days = dashboard.default_date_range_days or 90
        start_date = end_date - timedelta(days=days - 1)
        if start_date < seed_start:
            start_date = seed_start
    return start_date, end_date


def _build_dashboard(
    db: DbSession,
    principal: CurrentPrincipal,
    dashboard: Dashboard,
    start: date,
    end: date,
) -> DashboardOut:
    widgets = list(
        db.scalars(
            select(DashboardWidget)
            .where(
                DashboardWidget.dashboard_id == dashboard.id,
                DashboardWidget.organization_id == principal.organization_id,
                DashboardWidget.is_visible.is_(True),
            )
            .order_by(DashboardWidget.position)
        ).all()
    )
    out_widgets: list[WidgetOut] = []
    for w in widgets:
        metric_code = (w.config or {}).get("metric_code")
        value = unit = formula = caveats = None
        source_fields = None
        row_count = None
        if metric_code:
            result = compute_kpi(
                db, principal.organization_id, metric_code, start, end
            )
            if result:
                value = float(result.value)
                unit = result.unit
                formula = result.formula
                source_fields = list(result.source_fields)
                caveats = result.caveats
                row_count = result.row_count
        out_widgets.append(
            WidgetOut(
                id=str(w.id),
                title=w.title,
                widget_type=w.widget_type,
                position=w.position,
                is_visible=w.is_visible,
                metric_code=metric_code,
                metric_definition_id=(
                    str(w.metric_definition_id) if w.metric_definition_id else None
                ),
                value=value,
                unit=unit,
                formula=formula,
                source_fields=source_fields,
                caveats=caveats,
                row_count=row_count,
            )
        )
    return DashboardOut(
        id=str(dashboard.id),
        name=dashboard.name,
        description=dashboard.description,
        default_date_range_days=dashboard.default_date_range_days,
        is_default=dashboard.is_default,
        layout=dashboard.layout or {},
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        widgets=out_widgets,
    )


@router.get("", response_model=DashboardListResponse)
def list_dashboards(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    start_date: date | None = None,
    end_date: date | None = None,
) -> DashboardListResponse:
    rows = list(
        db.scalars(
            select(Dashboard)
            .where(Dashboard.organization_id == principal.organization_id)
            .order_by(Dashboard.is_default.desc(), Dashboard.name)
        ).all()
    )
    total = len(rows)
    start_idx = (page - 1) * page_size
    page_rows = rows[start_idx : start_idx + page_size]
    items = []
    for d in page_rows:
        start, end = _resolve_range(d, start_date, end_date)
        items.append(_build_dashboard(db, principal, d, start, end))
    return DashboardListResponse(
        items=items, page=page, page_size=page_size, total=total
    )


@router.get("/default", response_model=DashboardOut)
def get_default_dashboard(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> DashboardOut:
    dashboard = db.scalar(
        select(Dashboard).where(
            Dashboard.organization_id == principal.organization_id,
            Dashboard.is_default.is_(True),
        )
    )
    if dashboard is None:
        dashboard = db.scalar(
            select(Dashboard)
            .where(Dashboard.organization_id == principal.organization_id)
            .order_by(Dashboard.created_at)
        )
    if dashboard is None:
        raise AppError(404, "not_found", "No dashboard found")
    start, end = _resolve_range(dashboard, start_date, end_date)
    return _build_dashboard(db, principal, dashboard, start, end)


@router.get("/{dashboard_id}", response_model=DashboardOut)
def get_dashboard(
    dashboard_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> DashboardOut:
    try:
        did = uuid.UUID(dashboard_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dashboard not found") from exc
    dashboard = db.get(Dashboard, did)
    if dashboard is None or dashboard.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dashboard not found")
    start, end = _resolve_range(dashboard, start_date, end_date)
    return _build_dashboard(db, principal, dashboard, start, end)


@widgets_router.get("", response_model=dict)
def list_widgets_stub() -> dict:
    return {
        "status": "ok",
        "message": "Use GET /dashboards/default for widget KPIs. Layout customization is Milestone 3.",
    }
