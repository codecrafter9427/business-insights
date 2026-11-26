"""Ollama adapter stub — local open model only; falls back to DemoAIProvider."""

import logging

from app.ai.demo import DemoAIProvider
from app.schemas.common import AIRequestStub, AIResponseStub

logger = logging.getLogger(__name__)


class OllamaAIProvider:
    """
    Stub for local Ollama HTTP API.

    Milestone 3 will call {base_url}/api/generate with typed prompts and
    validated JSON. Until then, responses delegate to DemoAIProvider so demos
    never require a paid or remote model.
    """

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._fallback = DemoAIProvider()

    async def ask_metrics(self, request: AIRequestStub) -> AIResponseStub:
        logger.info("Ollama ask_metrics stub (%s @ %s) — using demo fallback", self.model, self.base_url)
        response = await self._fallback.ask_metrics(request)
        response.result["provider"] = "ollama-stub"
        response.explanation = f"[Ollama stub → demo] {response.explanation}"
        return response

    async def weekly_summary(self, request: AIRequestStub) -> AIResponseStub:
        logger.info("Ollama weekly_summary stub — using demo fallback")
        response = await self._fallback.weekly_summary(request)
        response.result["provider"] = "ollama-stub"
        return response

    async def metric_story(self, request: AIRequestStub) -> AIResponseStub:
        logger.info("Ollama metric_story stub — using demo fallback")
        response = await self._fallback.metric_story(request)
        response.result["provider"] = "ollama-stub"
        return response
