"""Saved reports + metric CSV export helpers (Milestone 2)."""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.core.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models import SavedReport
from app.services.kpi_engine import compute_kpi
from app.services.seed_math import SEED_MONTHS, month_end

router = APIRouter()


class SavedReportOut(BaseModel):
    id: str
    name: str
    description: str | None
    metric_codes: list
    filters: dict[str, Any]


class SavedReportListResponse(BaseModel):
    items: list[SavedReportOut]
    page: int
    page_size: int
    total: int


@router.get("", response_model=SavedReportListResponse)
def list_reports(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> SavedReportListResponse:
    rows = list(
        db.scalars(
            select(SavedReport)
            .where(SavedReport.organization_id == principal.organization_id)
            .order_by(SavedReport.name)
        ).all()
    )
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return SavedReportListResponse(
        items=[
            SavedReportOut(
                id=str(r.id),
                name=r.name,
                description=r.description,
                metric_codes=list(r.metric_codes or []),
                filters=r.filters or {},
            )
            for r in page_rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/export.csv")
def export_report_metrics_csv(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
    codes: str | None = Query(None, description="Comma-separated metric codes"),
) -> StreamingResponse:
    start = start_date or SEED_MONTHS[0]
    end = end_date or month_end(SEED_MONTHS[-1])
    if end < start:
        raise AppError(400, "invalid_range", "end_date must be on or after start_date")
    code_list = (
        [c.strip() for c in codes.split(",") if c.strip()]
        if codes
        else ["revenue", "expenses", "gross_margin", "receivables", "inventory_value", "service_completion_rate"]
    )
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=["code", "name", "value", "unit", "formula", "period_start", "period_end"],
    )
    writer.writeheader()
    for code in code_list:
        result = compute_kpi(db, principal.organization_id, code, start, end)
        if result:
            writer.writerow(
                {
                    "code": result.code,
                    "name": result.name,
                    "value": str(result.value),
                    "unit": result.unit,
                    "formula": result.formula,
                    "period_start": start.isoformat(),
                    "period_end": end.isoformat(),
                }
            )
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="report_metrics.csv"'},
    )
