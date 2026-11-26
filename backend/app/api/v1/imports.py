"""CSV import wizard API — upload, map, preview/validate, commit (Milestone 2)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import func, select

from fastapi import APIRouter, File, Form, UploadFile

from app.core.deps import CurrentPrincipal, DbSession, RequireMutator
from app.core.errors import AppError
from app.models import (
    AuditEvent,
    DataSource,
    DataSourceKind,
    Dataset,
    DatasetRow,
    ImportJob,
    ImportJobStatus,
    ImportMapping,
)
from app.services.csv_import import (
    measure_fields_from_schema,
    parse_csv_text,
    suggest_column_map,
    validate_mapped_rows,
)

router = APIRouter()


class ImportJobOut(BaseModel):
    id: str
    organization_id: str
    dataset_id: str | None
    status: str
    source_filename: str | None
    summary: dict[str, Any]
    error_message: str | None
    column_map: dict[str, Any] | None = None
    headers: list[str] = Field(default_factory=list)
    suggested_map: dict[str, str] = Field(default_factory=dict)


class ImportListResponse(BaseModel):
    items: list[ImportJobOut]
    page: int
    page_size: int
    total: int


class MappingBody(BaseModel):
    column_map: dict[str, str]


class PreviewResponse(BaseModel):
    import_job_id: str
    status: str
    preview_rows: list[dict[str, Any]]
    valid_count: int
    invalid_count: int
    invalid_rows: list[dict[str, Any]]
    column_map: dict[str, str]


class CommitResponse(BaseModel):
    import_job_id: str
    status: str
    summary: dict[str, Any]


def _job_out(job: ImportJob, mapping: ImportMapping | None = None) -> ImportJobOut:
    summary = dict(job.summary or {})
    headers = list(summary.get("headers") or [])
    suggested = dict(summary.get("suggested_map") or {})
    return ImportJobOut(
        id=str(job.id),
        organization_id=str(job.organization_id),
        dataset_id=str(job.dataset_id) if job.dataset_id else None,
        status=job.status,
        source_filename=job.source_filename,
        summary={
            k: v
            for k, v in summary.items()
            if k not in {"parsed_rows", "headers", "suggested_map"}
        },
        error_message=job.error_message,
        column_map=dict(mapping.column_map) if mapping else None,
        headers=headers,
        suggested_map=suggested,
    )


def _get_job(db: DbSession, principal: CurrentPrincipal, job_id: str) -> ImportJob:
    try:
        jid = uuid.UUID(job_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Import job not found") from exc
    job = db.get(ImportJob, jid)
    if job is None or job.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Import job not found")
    return job


def _get_mapping(db: DbSession, job: ImportJob) -> ImportMapping | None:
    return db.scalar(
        select(ImportMapping).where(ImportMapping.import_job_id == job.id)
    )


@router.get("", response_model=ImportListResponse)
def list_import_jobs(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = 1,
    page_size: int = 20,
) -> ImportListResponse:
    rows = list(
        db.scalars(
            select(ImportJob)
            .where(ImportJob.organization_id == principal.organization_id)
            .order_by(ImportJob.created_at.desc())
        ).all()
    )
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    items = []
    for job in page_rows:
        items.append(_job_out(job, _get_mapping(db, job)))
    return ImportListResponse(items=items, page=page, page_size=page_size, total=total)


@router.get("/{job_id}", response_model=ImportJobOut)
def get_import_job(
    job_id: str,
    db: DbSession,
    principal: CurrentPrincipal,
) -> ImportJobOut:
    job = _get_job(db, principal, job_id)
    return _job_out(job, _get_mapping(db, job))


@router.post("/upload", response_model=ImportJobOut, status_code=201)
async def upload_csv(
    db: DbSession,
    principal: RequireMutator,
    file: UploadFile = File(...),
    dataset_id: str = Form(...),
) -> ImportJobOut:
    try:
        did = uuid.UUID(dataset_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Dataset not found") from exc

    dataset = db.get(Dataset, did)
    if dataset is None or dataset.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dataset not found")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise AppError(400, "empty_file", "Uploaded file is empty")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AppError(400, "invalid_encoding", "CSV must be UTF-8") from exc

    try:
        headers, rows = parse_csv_text(text)
    except ValueError as exc:
        raise AppError(400, "invalid_csv", str(exc)) from exc

    schema = list(dataset.schema_fields or [])
    suggested = suggest_column_map(headers, schema)

    # Ensure CSV data source exists
    csv_source = db.scalar(
        select(DataSource).where(
            DataSource.organization_id == principal.organization_id,
            DataSource.kind == DataSourceKind.CSV.value,
        )
    )
    if csv_source is None:
        csv_source = DataSource(
            organization_id=principal.organization_id,
            name="CSV Imports",
            kind=DataSourceKind.CSV.value,
            description="User-uploaded CSV files",
            config={},
        )
        db.add(csv_source)
        db.flush()

    job = ImportJob(
        organization_id=principal.organization_id,
        dataset_id=dataset.id,
        created_by_user_id=principal.user_id,
        status=ImportJobStatus.PENDING.value,
        source_filename=file.filename or "upload.csv",
        summary={
            "headers": headers,
            "parsed_rows": rows,
            "row_count": len(rows),
            "suggested_map": suggested,
        },
    )
    db.add(job)
    db.flush()
    mapping = ImportMapping(
        organization_id=principal.organization_id,
        import_job_id=job.id,
        column_map=suggested,
        preview_rows=rows[:5],
    )
    db.add(mapping)
    db.add(
        AuditEvent(
            organization_id=principal.organization_id,
            actor_user_id=principal.user_id,
            action="import.uploaded",
            entity_type="import_job",
            entity_id=job.id,
            details={"filename": job.source_filename, "rows": len(rows)},
        )
    )
    db.commit()
    db.refresh(job)
    return _job_out(job, mapping)


@router.put("/{job_id}/mapping", response_model=ImportJobOut)
def set_mapping(
    job_id: str,
    body: MappingBody,
    db: DbSession,
    principal: RequireMutator,
) -> ImportJobOut:
    job = _get_job(db, principal, job_id)
    if job.status not in {
        ImportJobStatus.PENDING.value,
        ImportJobStatus.VALIDATING.value,
        ImportJobStatus.FAILED.value,
    }:
        raise AppError(409, "invalid_state", "Cannot change mapping for this job")

    mapping = _get_mapping(db, job)
    if mapping is None:
        mapping = ImportMapping(
            organization_id=principal.organization_id,
            import_job_id=job.id,
            column_map=body.column_map,
            preview_rows=[],
        )
        db.add(mapping)
    else:
        mapping.column_map = body.column_map
    db.commit()
    db.refresh(job)
    return _job_out(job, mapping)


@router.post("/{job_id}/preview", response_model=PreviewResponse)
def preview_import(
    job_id: str,
    db: DbSession,
    principal: RequireMutator,
) -> PreviewResponse:
    job = _get_job(db, principal, job_id)
    mapping = _get_mapping(db, job)
    if mapping is None or not mapping.column_map:
        raise AppError(400, "mapping_required", "Set column mapping before preview")

    dataset = db.get(Dataset, job.dataset_id) if job.dataset_id else None
    if dataset is None:
        raise AppError(400, "dataset_required", "Import job has no dataset")

    parsed_rows: list[dict[str, str]] = list((job.summary or {}).get("parsed_rows") or [])
    measure_fields = measure_fields_from_schema(list(dataset.schema_fields or []))
    try:
        valid, invalid = validate_mapped_rows(
            parsed_rows, dict(mapping.column_map), measure_fields
        )
    except ValueError as exc:
        raise AppError(400, "invalid_mapping", str(exc)) from exc

    job.status = ImportJobStatus.VALIDATING.value
    mapping.preview_rows = valid[:10]
    summary = dict(job.summary or {})
    summary["valid_count"] = len(valid)
    summary["invalid_count"] = len(invalid)
    summary["invalid_rows"] = invalid[:50]
    summary["validated_rows"] = valid
    job.summary = summary
    db.commit()

    return PreviewResponse(
        import_job_id=str(job.id),
        status=job.status,
        preview_rows=valid[:10],
        valid_count=len(valid),
        invalid_count=len(invalid),
        invalid_rows=invalid[:50],
        column_map=dict(mapping.column_map),
    )


@router.post("/{job_id}/commit", response_model=CommitResponse)
def commit_import(
    job_id: str,
    db: DbSession,
    principal: RequireMutator,
) -> CommitResponse:
    job = _get_job(db, principal, job_id)
    if job.status not in {
        ImportJobStatus.VALIDATING.value,
        ImportJobStatus.PENDING.value,
    }:
        raise AppError(409, "invalid_state", "Job cannot be committed in this state")

    dataset = db.get(Dataset, job.dataset_id) if job.dataset_id else None
    if dataset is None or dataset.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Dataset not found")

    mapping = _get_mapping(db, job)
    if mapping is None:
        raise AppError(400, "mapping_required", "Set column mapping before commit")

    summary = dict(job.summary or {})
    validated = summary.get("validated_rows")
    if validated is None:
        # Auto-validate if preview skipped
        parsed_rows = list(summary.get("parsed_rows") or [])
        measure_fields = measure_fields_from_schema(list(dataset.schema_fields or []))
        try:
            validated, invalid = validate_mapped_rows(
                parsed_rows, dict(mapping.column_map), measure_fields
            )
        except ValueError as exc:
            raise AppError(400, "invalid_mapping", str(exc)) from exc
        summary["invalid_count"] = len(invalid)
        summary["invalid_rows"] = invalid[:50]
    else:
        invalid = list(summary.get("invalid_rows") or [])

    job.status = ImportJobStatus.IMPORTING.value
    db.flush()

    imported = 0
    updated = 0
    for row in validated:
        period = date.fromisoformat(row["period_date"])
        dim_key = row["dimension_key"]
        existing = db.scalar(
            select(DatasetRow).where(
                DatasetRow.dataset_id == dataset.id,
                DatasetRow.period_date == period,
                DatasetRow.dimension_key == dim_key,
            )
        )
        if existing:
            if existing.organization_id != principal.organization_id:
                continue
            existing.measures = row["measures"]
            existing.dimensions = row["dimensions"]
            updated += 1
        else:
            db.add(
                DatasetRow(
                    organization_id=principal.organization_id,
                    dataset_id=dataset.id,
                    period_date=period,
                    dimension_key=dim_key,
                    dimensions=row["dimensions"],
                    measures=row["measures"],
                )
            )
            imported += 1

    db.flush()
    dataset.row_count = (
        db.scalar(
            select(func.count())
            .select_from(DatasetRow)
            .where(DatasetRow.dataset_id == dataset.id)
        )
        or 0
    )

    result_summary = {
        "rows_imported": imported,
        "rows_updated": updated,
        "invalid_rows": summary.get("invalid_count", len(invalid)),
        "invalid_row_samples": summary.get("invalid_rows", invalid)[:20],
        "valid_count": len(validated),
    }
    # Drop bulky payload from stored summary
    job.summary = {
        k: v
        for k, v in {**summary, **result_summary}.items()
        if k not in {"parsed_rows", "validated_rows"}
    }
    job.status = ImportJobStatus.COMPLETED.value
    job.error_message = None
    db.add(
        AuditEvent(
            organization_id=principal.organization_id,
            actor_user_id=principal.user_id,
            action="import.committed",
            entity_type="import_job",
            entity_id=job.id,
            details=result_summary,
        )
    )
    db.commit()
    return CommitResponse(
        import_job_id=str(job.id),
        status=job.status,
        summary=result_summary,
    )
