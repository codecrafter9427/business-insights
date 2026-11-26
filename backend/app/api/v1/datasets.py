"""Datasets API — list/detail/rows + CSV export (Milestone 2)."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date

from pydantic import BaseModel

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core.deps import CurrentPrincipal, DbSession, RequireMutator
from app.core.errors import AppError
from app.models import Dataset, DatasetRow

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


class DatasetRowOut(BaseModel):
    id: str
    period_date: str
    dimension_key: str
    dimensions: dict
    measures: dict


class DatasetRowsResponse(BaseModel):
    items: list[DatasetRowOut]
    page: int
    page_size: int
    total: int
    dataset_id: str


class DatasetPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    is_archived: bool | None = None


def _dataset_out(d: Dataset) -> DatasetOut:
    return DatasetOut(
        id=str(d.id),
        organization_id=str(d.organization_id),
        name=d.name,
        description=d.description,
        row_count=d.row_count,
        data_source_id=str(d.data_source_id),
        schema_fields=list(d.schema_fields or []),
        is_archived=d.is_archived,
    )


def _get_org_dataset(db: DbSession, principal: CurrentPrincipal, dataset_id: str) -> Dataset:
    try:
        did = uuid.UUID(dataset_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dataset not found") from exc
    dataset = db.get(Dataset, did)
    if dataset is None or dataset.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dataset not found")
    return dataset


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
        items=[_dataset_out(d) for d in page_rows],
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
    return _dataset_out(_get_org_dataset(db, principal, dataset_id))


@router.patch("/{dataset_id}", response_model=DatasetOut)
def patch_dataset(
    dataset_id: str,
    body: DatasetPatch,
    db: DbSession,
    principal: RequireMutator,
) -> DatasetOut:
    dataset = _get_org_dataset(db, principal, dataset_id)
    if body.name is not None:
        dataset.name = body.name.strip()
    if body.description is not None:
        dataset.description = body.description
    if body.is_archived is not None:
        dataset.is_archived = body.is_archived
    db.commit()
    db.refresh(dataset)
    return _dataset_out(dataset)


@router.get("/{dataset_id}/rows", response_model=DatasetRowsResponse)
def list_dataset_rows(
    dataset_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    start_date: date | None = None,
    end_date: date | None = None,
) -> DatasetRowsResponse:
    dataset = _get_org_dataset(db, principal, dataset_id)
    stmt = select(DatasetRow).where(
        DatasetRow.organization_id == principal.organization_id,
        DatasetRow.dataset_id == dataset.id,
    )
    if start_date:
        stmt = stmt.where(DatasetRow.period_date >= start_date)
    if end_date:
        stmt = stmt.where(DatasetRow.period_date <= end_date)
    rows = list(
        db.scalars(stmt.order_by(DatasetRow.period_date, DatasetRow.dimension_key)).all()
    )
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return DatasetRowsResponse(
        items=[
            DatasetRowOut(
                id=str(r.id),
                period_date=r.period_date.isoformat(),
                dimension_key=r.dimension_key,
                dimensions=r.dimensions or {},
                measures=r.measures or {},
            )
            for r in page_rows
        ],
        page=page,
        page_size=page_size,
        total=total,
        dataset_id=str(dataset.id),
    )


@router.get("/{dataset_id}/export.csv")
def export_dataset_csv(
    dataset_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> StreamingResponse:
    dataset = _get_org_dataset(db, principal, dataset_id)
    stmt = select(DatasetRow).where(
        DatasetRow.organization_id == principal.organization_id,
        DatasetRow.dataset_id == dataset.id,
    )
    if start_date:
        stmt = stmt.where(DatasetRow.period_date >= start_date)
    if end_date:
        stmt = stmt.where(DatasetRow.period_date <= end_date)
    rows = list(
        db.scalars(stmt.order_by(DatasetRow.period_date, DatasetRow.dimension_key)).all()
    )

    measure_keys: list[str] = []
    for r in rows:
        for k in (r.measures or {}):
            if k not in measure_keys:
                measure_keys.append(k)

    buf = io.StringIO()
    headers = ["period_date", "dimension_key", *measure_keys]
    writer = csv.DictWriter(buf, fieldnames=headers)
    writer.writeheader()
    for r in rows:
        row = {
            "period_date": r.period_date.isoformat(),
            "dimension_key": r.dimension_key,
        }
        for k in measure_keys:
            row[k] = (r.measures or {}).get(k, "")
        writer.writerow(row)

    filename = f"{dataset.name.replace(' ', '_').lower()}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
