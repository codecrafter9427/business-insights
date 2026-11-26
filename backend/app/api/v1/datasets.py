"""Datasets API stub — Coming Soon."""

from fastapi import APIRouter

from app.schemas.common import ComingSoonResponse

router = APIRouter()


@router.get("", response_model=ComingSoonResponse)
def list_datasets() -> ComingSoonResponse:
    return ComingSoonResponse(
        message="Dataset list and CRUD are Coming Soon (scaffold).",
        group="datasets",
    )
