"""AIProvider protocol and factory. Backend-only model calls; no paid APIs."""

from typing import Protocol

from app.core.config import get_settings
from app.schemas.common import AIRequestStub, AIResponseStub


class AIProvider(Protocol):
    """Swapable AI backend. Implementations must not mutate business records."""

    async def ask_metrics(self, request: AIRequestStub) -> AIResponseStub: ...

    async def weekly_summary(self, request: AIRequestStub) -> AIResponseStub: ...

    async def metric_story(self, request: AIRequestStub) -> AIResponseStub: ...


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider.lower() == "ollama":
        from app.ai.ollama import OllamaAIProvider

        return OllamaAIProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
        )
    from app.ai.demo import DemoAIProvider

    return DemoAIProvider()
