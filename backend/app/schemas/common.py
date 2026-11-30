"""Shared response schemas."""

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "business-insights"
    version: str = "0.7.0-m7"


class ReadyResponse(BaseModel):
    """Readiness probe — DB connectivity (and connector vault when enabled)."""

    status: str
    service: str = "business-insights"
    version: str = "0.7.0-m7"
    database: str
    connectors_enabled: bool = False
    connector_vault: str = "n/a"
    detail: str | None = None


class ComingSoonResponse(BaseModel):
    status: str = "coming_soon"
    message: str
    group: str


class AIRequestStub(BaseModel):
    """Baseline AI request shape — full schemas later."""

    input: str
    context_ids: list[str] = Field(default_factory=list)
    options: dict[str, Any] = Field(default_factory=dict)


class AISourceStub(BaseModel):
    type: str
    id: str
    label: str


class AIResponseStub(BaseModel):
    result: dict[str, Any]
    explanation: str
    sources: list[AISourceStub] = Field(default_factory=list)
    requires_confirmation: bool = False
