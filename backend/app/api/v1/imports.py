"""CSV imports API stub — Coming Soon (no wizard yet)."""

from fastapi import APIRouter

from app.schemas.common import ComingSoonResponse

router = APIRouter()


@router.get("", response_model=ComingSoonResponse)
def list_import_jobs() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="CSV import jobs, mapping, and preview are Coming Soon.",
        group="imports",
    )
