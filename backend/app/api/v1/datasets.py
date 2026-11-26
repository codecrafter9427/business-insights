"""Datasets API — Milestone 1 org-scoped list; full CRUD is Milestone 2."""

from __future__ import annotations

import uuid

from pydantic import BaseModel
from sqlalchemy import select

from fastapi import APIRouter, Query

from app.core.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models import Dataset

router = APIRouter()


class DatasetOut(BaseModel):
    id: str
    organization_id: str
    name: str
    description: str | None
    row_count: int
    data_source_id: str
    schema_fields: list
    is_archived: bool


class DatasetListResponse(BaseModel):
    items: list[DatasetOut]
    page: int
    page_size: int
    total: int


@router.get("", response_model=DatasetListResponse)
def list_datasets(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
) -> DatasetListResponse:
    stmt = select(Dataset).where(
        Dataset.organization_id == principal.organization_id,
        Dataset.is_archived.is_(False),
    )
    if search:
        stmt = stmt.where(Dataset.name.ilike(f"%{search.strip()}%"))
    rows = list(db.scalars(stmt.order_by(Dataset.name)).all())
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return DatasetListResponse(
        items=[
            DatasetOut(
                id=str(d.id),
                organization_id=str(d.organization_id),
                name=d.name,
                description=d.description,
                row_count=d.row_count,
                data_source_id=str(d.data_source_id),
                schema_fields=list(d.schema_fields or []),
                is_archived=d.is_archived,
            )
            for d in page_rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
) -> DatasetOut:
    try:
        did = uuid.UUID(dataset_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dataset not found") from exc
    dataset = db.get(Dataset, did)
    # Org scoping: hide existence across tenants
    if dataset is None or dataset.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dataset not found")
    return DatasetOut(
        id=str(dataset.id),
        organization_id=str(dataset.organization_id),
        name=dataset.name,
        description=dataset.description,
        row_count=dataset.row_count,
        data_source_id=str(dataset.data_source_id),
        schema_fields=list(dataset.schema_fields or []),
        is_archived=dataset.is_archived,
    )
