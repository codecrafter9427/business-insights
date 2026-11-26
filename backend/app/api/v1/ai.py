"""AI endpoints — allowlisted metric tools + Demo/Ollama providers (read-only)."""

from __future__ import annotations

from fastapi import APIRouter

from app.ai import get_ai_provider
from app.core.deps import CurrentPrincipal, DbSession
from app.schemas.common import AIRequestStub, AIResponseStub
from app.services.metric_tools import (
    build_ask_tool_bundle,
    build_metric_story_bundle,
    build_weekly_tool_bundle,
)

router = APIRouter()


def _with_bundle(body: AIRequestStub, bundle: dict) -> AIRequestStub:
    options = dict(body.options or {})
    options["_tool_bundle"] = bundle
    return AIRequestStub(
        input=body.input,
        context_ids=list(body.context_ids or []),
        options=options,
    )


@router.post("/ask-metrics", response_model=AIResponseStub)
async def ask_metrics(
    body: AIRequestStub,
    db: DbSession,
    principal: CurrentPrincipal,
) -> AIResponseStub:
    """NL question over allowlisted metric tools. Never mutates records."""
    bundle = build_ask_tool_bundle(
        db,
        principal.organization_id,
        body.input,
        body.options,
    )
    provider = get_ai_provider()
    return await provider.ask_metrics(_with_bundle(body, bundle))


@router.post("/weekly-summary", response_model=AIResponseStub)
async def weekly_summary(
    body: AIRequestStub,
    db: DbSession,
    principal: CurrentPrincipal,
) -> AIResponseStub:
    """Period comparison summary from retrieved KPIs (read-only)."""
    bundle = build_weekly_tool_bundle(db, principal.organization_id, body.options)
    provider = get_ai_provider()
    question = body.input or "Weekly period comparison"
    return await provider.weekly_summary(
        _with_bundle(
            AIRequestStub(
                input=question,
                context_ids=body.context_ids,
                options=body.options,
            ),
            bundle,
        )
    )


@router.post("/metric-story", response_model=AIResponseStub)
async def metric_story(
    body: AIRequestStub,
    db: DbSession,
    principal: CurrentPrincipal,
) -> AIResponseStub:
    """Metric Story differentiator — traceable narrative from retrieved facts."""
    bundle = build_metric_story_bundle(
        db,
        principal.organization_id,
        body.input,
        body.options,
    )
    provider = get_ai_provider()
    return await provider.metric_story(_with_bundle(body, bundle))
