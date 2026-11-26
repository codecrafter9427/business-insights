"""Metrics and metric-definitions stubs — Coming Soon."""

from fastapi import APIRouter

from app.schemas.common import ComingSoonResponse

router = APIRouter()
definitions_router = APIRouter()


@router.get("", response_model=ComingSoonResponse)
def list_metrics() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Metric snapshots and KPI calculations are Coming Soon.",
        group="metrics",
    )


@definitions_router.get("", response_model=ComingSoonResponse)
def list_metric_definitions() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Metric definition CRUD is Coming Soon.",
        group="metric-definitions",
    )
