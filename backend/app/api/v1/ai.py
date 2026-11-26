"""AI endpoints — Demo/Ollama stubs only; no real metric Q&A yet."""

from fastapi import APIRouter

from app.ai import get_ai_provider
from app.schemas.common import AIRequestStub, AIResponseStub

router = APIRouter()


@router.post("/ask-metrics", response_model=AIResponseStub)
async def ask_metrics(body: AIRequestStub) -> AIResponseStub:
    provider = get_ai_provider()
    return await provider.ask_metrics(body)


@router.post("/weekly-summary", response_model=AIResponseStub)
async def weekly_summary(body: AIRequestStub) -> AIResponseStub:
    provider = get_ai_provider()
    return await provider.weekly_summary(body)


@router.post("/metric-story", response_model=AIResponseStub)
async def metric_story(body: AIRequestStub) -> AIResponseStub:
    provider = get_ai_provider()
    return await provider.metric_story(body)
