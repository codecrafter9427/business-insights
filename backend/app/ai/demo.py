"""Deterministic DemoAIProvider — works without Ollama installed."""

from app.schemas.common import AIRequestStub, AIResponseStub, AISourceStub


class DemoAIProvider:
    """Returns fixed, labeled stub narratives. No network calls."""

    async def ask_metrics(self, request: AIRequestStub) -> AIResponseStub:
        return AIResponseStub(
            result={
                "answer": "Insufficient data: metric tools and snapshots are not seeded yet.",
                "metric": None,
                "date_range": None,
                "provider": "demo",
            },
            explanation=(
                "DemoAIProvider stub. Real ask-metrics will use allowlisted metric tools "
                f"for input: {request.input[:120]!r}."
            ),
            sources=[],
            requires_confirmation=False,
        )

    async def weekly_summary(self, request: AIRequestStub) -> AIResponseStub:
        return AIResponseStub(
            result={
                "summary": "Weekly summary unavailable until seed metrics exist.",
                "comparisons": [],
                "provider": "demo",
            },
            explanation="Demo stub for period comparison narrative.",
            sources=[],
            requires_confirmation=False,
        )

    async def metric_story(self, request: AIRequestStub) -> AIResponseStub:
        return AIResponseStub(
            result={
                "title": "Metric Story (stub)",
                "what_changed": "No metric snapshots available in scaffold.",
                "dimensions": [],
                "investigate_next": [
                    "Seed 12 months of demo data",
                    "Implement metric definitions and snapshots",
                ],
                "facts": [],
                "hypotheses": [],
                "provider": "demo",
            },
            explanation=(
                "Metric Story differentiator stub. Claims must later link to metric + date range; "
                "no fabricated figures."
            ),
            sources=[
                AISourceStub(
                    type="placeholder",
                    id="00000000-0000-0000-0000-000000000000",
                    label="Seed data not yet loaded",
                )
            ],
            requires_confirmation=False,
        )
