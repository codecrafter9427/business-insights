"""Dashboards and widgets stubs — Coming Soon."""

from fastapi import APIRouter

from app.schemas.common import ComingSoonResponse

router = APIRouter()
widgets_router = APIRouter()


@router.get("", response_model=ComingSoonResponse)
def list_dashboards() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Dashboards and layout customization are Coming Soon.",
        group="dashboards",
    )


@widgets_router.get("", response_model=ComingSoonResponse)
def list_widgets() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Dashboard widgets are Coming Soon.",
        group="widgets",
    )
