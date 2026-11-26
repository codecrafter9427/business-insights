"""Shared response schemas."""

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "business-insights"
    version: str = "0.1.0-scaffold"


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
