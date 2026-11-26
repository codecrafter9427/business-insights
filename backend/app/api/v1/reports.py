"""Saved reports API stub — Coming Soon."""

from fastapi import APIRouter

from app.schemas.common import ComingSoonResponse

router = APIRouter()


@router.get("", response_model=ComingSoonResponse)
def list_reports() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Saved reports and CSV export are Coming Soon.",
        group="reports",
    )
