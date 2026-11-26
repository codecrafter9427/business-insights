"""Dashboards API — KPI board, charts data, layout customization (M4)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from fastapi import APIRouter, Query

from app.core.deps import CurrentPrincipal, DbSession, RequireMutator
from app.core.errors import AppError
from app.models import Dashboard, DashboardWidget
from app.services.kpi_engine import (
    compute_kpi,
    dimension_breakdown,
    metric_trend,
    service_funnel,
)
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
    chart: dict[str, Any] | None = None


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


class WidgetPatch(BaseModel):
    position: int | None = None
    is_visible: bool | None = None
    title: str | None = None


class WidgetReorderItem(BaseModel):
    id: str
    position: int
    is_visible: bool = True


class LayoutUpdate(BaseModel):
    layout: dict[str, Any] = Field(default_factory=dict)
    widgets: list[WidgetReorderItem] | None = None


def _resolve_range(
    dashboard: Dashboard,
    start_date: date | None,
    end_date: date | None,
) -> tuple[date, date]:
    if start_date and end_date:
        if end_date < start_date:
            raise AppError(400, "invalid_range", "end_date must be on or after start_date")
        return start_date, end_date
    seed_start, seed_end = SEED_MONTHS[0], month_end(SEED_MONTHS[-1])
    if end_date is None:
        end_date = seed_end
    if start_date is None:
        days = dashboard.default_date_range_days or 90
        start_date = end_date - timedelta(days=days - 1)
        if start_date < seed_start:
            start_date = seed_start
    return start_date, end_date


def _chart_payload(
    db: DbSession,
    principal: CurrentPrincipal,
    widget: DashboardWidget,
    start: date,
    end: date,
) -> dict[str, Any] | None:
    cfg = widget.config or {}
    wtype = widget.widget_type
    metric_code = cfg.get("metric_code")
    if wtype == "trend" and metric_code:
        return {
            "kind": "trend",
            "metric_code": metric_code,
            "series": metric_trend(
                db, principal.organization_id, metric_code, start, end
            ),
        }
    if wtype == "breakdown" and metric_code:
        return {
            "kind": "breakdown",
            "metric_code": metric_code,
            "items": dimension_breakdown(
                db,
                principal.organization_id,
                metric_code,
                start,
                end,
                limit=int(cfg.get("limit", 10)),
            ),
        }
    if wtype == "funnel":
        return {
            "kind": "funnel",
            "items": service_funnel(db, principal.organization_id, start, end),
        }
    return None


def _build_dashboard(
    db: DbSession,
    principal: CurrentPrincipal,
    dashboard: Dashboard,
    start: date,
    end: date,
    *,
    include_hidden: bool = False,
) -> DashboardOut:
    stmt = (
        select(DashboardWidget)
        .where(
            DashboardWidget.dashboard_id == dashboard.id,
            DashboardWidget.organization_id == principal.organization_id,
        )
        .order_by(DashboardWidget.position)
    )
    if not include_hidden:
        stmt = stmt.where(DashboardWidget.is_visible.is_(True))
    widgets = list(db.scalars(stmt).all())
    out_widgets: list[WidgetOut] = []
    for w in widgets:
        metric_code = (w.config or {}).get("metric_code")
        value = unit = formula = caveats = None
        source_fields = None
        row_count = None
        chart = _chart_payload(db, principal, w, start, end)
        if w.widget_type == "kpi" and metric_code:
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
                chart=chart,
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


def _get_default(db: DbSession, organization_id: uuid.UUID) -> Dashboard:
    dashboard = db.scalar(
        select(Dashboard).where(
            Dashboard.organization_id == organization_id,
            Dashboard.is_default.is_(True),
        )
    )
    if dashboard is None:
        dashboard = db.scalar(
            select(Dashboard)
            .where(Dashboard.organization_id == organization_id)
            .order_by(Dashboard.created_at)
        )
    if dashboard is None:
        raise AppError(404, "not_found", "No dashboard found")
    return dashboard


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
    include_hidden: bool = Query(False),
) -> DashboardOut:
    dashboard = _get_default(db, principal.organization_id)
    start, end = _resolve_range(dashboard, start_date, end_date)
    return _build_dashboard(
        db, principal, dashboard, start, end, include_hidden=include_hidden
    )


@router.get("/{dashboard_id}", response_model=DashboardOut)
def get_dashboard(
    dashboard_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
    include_hidden: bool = Query(False),
) -> DashboardOut:
    try:
        did = uuid.UUID(dashboard_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dashboard not found") from exc
    dashboard = db.get(Dashboard, did)
    if dashboard is None or dashboard.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dashboard not found")
    start, end = _resolve_range(dashboard, start_date, end_date)
    return _build_dashboard(
        db, principal, dashboard, start, end, include_hidden=include_hidden
    )


@router.patch("/{dashboard_id}/layout", response_model=DashboardOut)
def update_dashboard_layout(
    dashboard_id: str,
    body: LayoutUpdate,
    db: DbSession,
    principal: RequireMutator,
    start_date: date | None = None,
    end_date: date | None = None,
) -> DashboardOut:
    """Reorder / hide widgets and update layout JSON."""
    try:
        did = uuid.UUID(dashboard_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dashboard not found") from exc
    dashboard = db.get(Dashboard, did)
    if dashboard is None or dashboard.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dashboard not found")
    if body.layout is not None:
        dashboard.layout = body.layout
    if body.widgets:
        existing = list(
            db.scalars(
                select(DashboardWidget).where(
                    DashboardWidget.dashboard_id == dashboard.id,
                    DashboardWidget.organization_id == principal.organization_id,
                )
            ).all()
        )
        by_id = {str(w.id): w for w in existing}
        for item in body.widgets:
            widget = by_id.get(item.id)
            if widget is None:
                raise AppError(404, "not_found", f"Widget {item.id} not found")
            widget.position = item.position
            widget.is_visible = item.is_visible
    db.commit()
    db.refresh(dashboard)
    start, end = _resolve_range(dashboard, start_date, end_date)
    return _build_dashboard(
        db, principal, dashboard, start, end, include_hidden=True
    )


@widgets_router.get("", response_model=dict)
def list_widgets(
    db: DbSession,
    principal: CurrentPrincipal,
) -> dict:
    dashboard = _get_default(db, principal.organization_id)
    widgets = list(
        db.scalars(
            select(DashboardWidget)
            .where(
                DashboardWidget.dashboard_id == dashboard.id,
                DashboardWidget.organization_id == principal.organization_id,
            )
            .order_by(DashboardWidget.position)
        ).all()
    )
    return {
        "dashboard_id": str(dashboard.id),
        "items": [
            {
                "id": str(w.id),
                "title": w.title,
                "widget_type": w.widget_type,
                "position": w.position,
                "is_visible": w.is_visible,
                "metric_code": (w.config or {}).get("metric_code"),
            }
            for w in widgets
        ],
        "total": len(widgets),
    }


@widgets_router.patch("/{widget_id}", response_model=WidgetOut)
def patch_widget(
    widget_id: str,
    body: WidgetPatch,
    db: DbSession,
    principal: RequireMutator,
) -> WidgetOut:
    try:
        wid = uuid.UUID(widget_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Widget not found") from exc
    widget = db.get(DashboardWidget, wid)
    if widget is None or widget.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Widget not found")
    if body.position is not None:
        widget.position = body.position
    if body.is_visible is not None:
        widget.is_visible = body.is_visible
    if body.title is not None:
        widget.title = body.title
    db.commit()
    db.refresh(widget)
    dashboard = db.get(Dashboard, widget.dashboard_id)
    assert dashboard is not None
    start, end = _resolve_range(dashboard, None, None)
    built = _build_dashboard(
        db, principal, dashboard, start, end, include_hidden=True
    )
    match = next((w for w in built.widgets if w.id == str(widget.id)), None)
    if match is None:
        raise AppError(404, "not_found", "Widget not found after update")
    return match
