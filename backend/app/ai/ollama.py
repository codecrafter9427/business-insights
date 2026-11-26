"""Optional Ollama adapter — local open model only; DemoAIProvider fallback."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.ai.demo import DemoAIProvider
from app.schemas.common import AIRequestStub, AIResponseStub

logger = logging.getLogger(__name__)


class OllamaAIProvider:
    """
    Calls local Ollama /api/generate when reachable.

    On any failure (unreachable, timeout, invalid JSON), falls back to
    DemoAIProvider using the same retrieved metric tool bundle so demos
    never require a paid or remote model.
    """

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._fallback = DemoAIProvider()

    async def ask_metrics(self, request: AIRequestStub) -> AIResponseStub:
        return await self._with_optional_ollama(request, "ask_metrics")

    async def weekly_summary(self, request: AIRequestStub) -> AIResponseStub:
        return await self._with_optional_ollama(request, "weekly_summary")

    async def metric_story(self, request: AIRequestStub) -> AIResponseStub:
        return await self._with_optional_ollama(request, "metric_story")

    async def _with_optional_ollama(
        self,
        request: AIRequestStub,
        method: str,
    ) -> AIResponseStub:
        demo_fn = getattr(self._fallback, method)
        demo_response: AIResponseStub = await demo_fn(request)

        try:
            narrative = await self._generate(request, method, demo_response)
        except Exception as exc:  # noqa: BLE001 — intentional soft fallback
            logger.info("Ollama unavailable (%s); using DemoAIProvider", exc)
            demo_response.result["provider"] = "ollama-fallback-demo"
            demo_response.explanation = (
                f"[Ollama unreachable → demo] {demo_response.explanation}"
            )
            return demo_response

        if narrative:
            # Keep structured facts/hypotheses from demo; only polish explanation text
            demo_response.explanation = narrative
            demo_response.result["provider"] = "ollama"
            if method == "ask_metrics" and "answer" in demo_response.result:
                # Prefer structured answer; attach Ollama prose as narrative_note
                demo_response.result["narrative_note"] = narrative
            elif method == "weekly_summary" and "summary" in demo_response.result:
                demo_response.result["narrative_note"] = narrative
            elif method == "metric_story":
                demo_response.result["narrative_note"] = narrative
        else:
            demo_response.result["provider"] = "ollama-fallback-demo"

        return demo_response

    async def _generate(
        self,
        request: AIRequestStub,
        method: str,
        demo_response: AIResponseStub,
    ) -> str | None:
        bundle = (request.options or {}).get("_tool_bundle") or {}
        prompt = (
            "You are Business Insights. Explain ONLY the provided metric facts. "
            "Do not invent numbers. Separate facts from hypotheses. "
            "If insufficient_data is true, say so clearly.\n"
            f"Task: {method}\n"
            f"User input: {request.input}\n"
            f"Tool bundle JSON:\n{json.dumps(bundle, default=str)[:6000]}\n"
            f"Structured demo result JSON:\n"
            f"{json.dumps(demo_response.result, default=str)[:4000]}\n"
            "Write a short plain-language explanation (max 120 words)."
        )
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2},
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            res = await client.post(f"{self.base_url}/api/generate", json=payload)
            res.raise_for_status()
            data = res.json()
        text = (data.get("response") or "").strip()
        return text or None
