"""API v1 routers."""

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    alerts,
    auth,
    connectors,
    dashboards,
    datasets,
    demo,
    imports,
    metrics,
    reports,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(imports.router, prefix="/imports", tags=["imports"])
api_router.include_router(metrics.router, prefix="/metrics", tags=["metrics"])
api_router.include_router(metrics.definitions_router, prefix="/metric-definitions", tags=["metric-definitions"])
api_router.include_router(dashboards.router, prefix="/dashboards", tags=["dashboards"])
api_router.include_router(dashboards.widgets_router, prefix="/widgets", tags=["widgets"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
api_router.include_router(ai.router, prefix="/ai", tags=["ai"])
api_router.include_router(connectors.router, prefix="/connectors", tags=["connectors"])
api_router.include_router(demo.router, prefix="/demo", tags=["demo"])
