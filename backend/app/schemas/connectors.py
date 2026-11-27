"""Pydantic schemas for connector APIs — never include secrets."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ConnectorConnectionOut(BaseModel):
    id: UUID
    product_key: str
    display_name: str
    base_url: str
    status: str
    api_version: str | None = None
    external_organization_hint: str | None = None
    last_health_at: datetime | None = None
    last_sync_at: datetime | None = None
    last_error: str | None = None
    capabilities: dict[str, Any] = Field(default_factory=dict)
    has_credential: bool = False
    token_hint: str | None = None
    metric_codes: list[str] = Field(default_factory=list)


class ConnectorListResponse(BaseModel):
    enabled: bool
    items: list[ConnectorConnectionOut]
    total: int
    catalog: list[dict[str, Any]] = Field(default_factory=list)


class ConnectorCreateRequest(BaseModel):
    product_key: str
    base_url: str | None = None
    display_name: str | None = None
    external_organization_hint: str | None = None


class ConnectorConnectRequest(BaseModel):
    api_token: str = Field(min_length=1, max_length=4096)
    external_organization_hint: str | None = None
    base_url: str | None = None


class ConnectorHealthResponse(BaseModel):
    connection_id: UUID
    ok: bool
    status: str
    api_version: str | None = None
    http_status: int | None = None
    body: dict[str, Any] = Field(default_factory=dict)
    error: dict[str, Any] | None = None


class ConnectorSyncRunOut(BaseModel):
    id: UUID
    connection_id: UUID
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    rows_written: int
    partial: bool
    missing_codes: list[Any] = Field(default_factory=list)
    http_statuses: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    summary: dict[str, Any] = Field(default_factory=dict)


class ConnectorSyncRunsResponse(BaseModel):
    items: list[ConnectorSyncRunOut]
    total: int
