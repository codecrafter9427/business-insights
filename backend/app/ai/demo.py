"""Deterministic DemoAIProvider — explains retrieved metric tools only."""

from __future__ import annotations

from typing import Any

from app.ai.formatting import (
    claim_link,
    format_delta,
    format_metric_value,
    sources_from_facts,
)
from app.schemas.common import AIRequestStub, AIResponseStub, AISourceStub


class DemoAIProvider:
    """
    No network calls. Narratives are built only from allowlisted tool bundles
    passed via request.options['_tool_bundle'] by the API layer.
    """

    async def ask_metrics(self, request: AIRequestStub) -> AIResponseStub:
        bundle = _bundle(request)
        if bundle.get("insufficient_data"):
            return AIResponseStub(
                result={
                    "answer": f"Insufficient data: {bundle.get('reason')}",
                    "metric": bundle.get("metric_code"),
                    "date_range": {
                        "start": bundle.get("period_start"),
                        "end": bundle.get("period_end"),
                    },
                    "facts": [],
                    "hypotheses": [],
                    "insufficient_data": True,
                    "provider": "demo",
                    "tools_used": bundle.get("tools_used", []),
                },
                explanation=(
                    "DemoAIProvider: no allowlisted metric fact was retrieved for this question. "
                    "AI cannot invent figures."
                ),
                sources=[],
                requires_confirmation=False,
            )

        facts = bundle.get("facts") or []
        fact = facts[0]
        metric = fact["code"]
        date_range = {
            "start": fact["period_start"],
            "end": fact["period_end"],
        }
        value_str = format_metric_value(float(fact["value"]), fact["unit"])
        fact_line = (
            f"{fact['name']} was {value_str} for "
            f"{date_range['start']}–{date_range['end']} "
            f"({fact['row_count']} source row(s); formula: {fact['formula']})."
        )
        return AIResponseStub(
            result={
                "answer": fact_line,
                "metric": metric,
                "date_range": date_range,
                "facts": [
                    {
                        "text": fact_line,
                        "claim": claim_link(metric, date_range["start"], date_range["end"]),
                        "value": fact["value"],
                        "unit": fact["unit"],
                        "row_count": fact["row_count"],
                    }
                ],
                "hypotheses": [
                    {
                        "text": (
                            "Any causal explanation beyond this retrieved value is a hypothesis "
                            "and is not certified by Business Insights."
                        ),
                        "claim": claim_link(metric, date_range["start"], date_range["end"]),
                    }
                ],
                "insufficient_data": False,
                "provider": "demo",
                "tools_used": bundle.get("tools_used", ["get_metric"]),
            },
            explanation=(
                "Deterministic demo answer from allowlisted get_metric tool. "
                f"Question: {request.input[:160]!r}."
            ),
            sources=[AISourceStub(**s) for s in sources_from_facts(facts)],
            requires_confirmation=False,
        )

    async def weekly_summary(self, request: AIRequestStub) -> AIResponseStub:
        bundle = _bundle(request)
        if bundle.get("insufficient_data"):
            return AIResponseStub(
                result={
                    "summary": f"Insufficient data: {bundle.get('reason')}",
                    "comparisons": [],
                    "facts": [],
                    "hypotheses": [],
                    "insufficient_data": True,
                    "current_period": bundle.get("current_period"),
                    "prior_period": bundle.get("prior_period"),
                    "provider": "demo",
                    "tools_used": bundle.get("tools_used", []),
                },
                explanation="DemoAIProvider: no period comparisons available.",
                sources=[],
                requires_confirmation=False,
            )

        comparisons = bundle.get("comparisons") or []
        current = bundle["current_period"]
        prior = bundle["prior_period"]
        lines: list[str] = []
        facts_out: list[dict[str, Any]] = []
        for cmp in comparisons:
            cur = cmp["current"]
            delta_txt = format_delta(cmp["delta"], cmp["unit"], cmp.get("delta_pct"))
            line = (
                f"{cmp['name']}: {format_metric_value(cur['value'], cmp['unit'])} "
                f"in {current['start']}–{current['end']} vs "
                f"{format_metric_value(cmp['prior']['value'], cmp['unit'])} "
                f"in {prior['start']}–{prior['end']} ({delta_txt})."
            )
            lines.append(line)
            facts_out.append(
                {
                    "text": line,
                    "claim": claim_link(cmp["code"], current["start"], current["end"]),
                    "metric": cmp["code"],
                    "delta": cmp["delta"],
                    "delta_pct": cmp.get("delta_pct"),
                }
            )

        summary = (
            f"Period comparison ({current['start']}–{current['end']} vs "
            f"{prior['start']}–{prior['end']}). "
            + " ".join(lines)
        )
        return AIResponseStub(
            result={
                "summary": summary,
                "comparisons": comparisons,
                "facts": facts_out,
                "hypotheses": [
                    {
                        "text": (
                            "Movement between periods may reflect seasonality or one-off "
                            "events; investigate underlying rows before acting."
                        ),
                        "claim": claim_link(
                            comparisons[0]["code"] if comparisons else "revenue",
                            current["start"],
                            current["end"],
                        ),
                    }
                ],
                "insufficient_data": False,
                "current_period": current,
                "prior_period": prior,
                "cadence_note": bundle.get("cadence_note"),
                "provider": "demo",
                "tools_used": bundle.get("tools_used", ["compare_periods"]),
            },
            explanation=(
                "Deterministic weekly/period summary from allowlisted compare_periods tools. "
                "Figures are retrieved KPIs only."
            ),
            sources=[AISourceStub(**s) for s in sources_from_facts(bundle.get("facts") or [])],
            requires_confirmation=False,
        )

    async def metric_story(self, request: AIRequestStub) -> AIResponseStub:
        bundle = _bundle(request)
        if bundle.get("insufficient_data"):
            return AIResponseStub(
                result={
                    "title": "Metric Story — insufficient data",
                    "what_changed": bundle.get("reason"),
                    "dimensions": [],
                    "investigate_next": [
                        "Widen the date range or import more rows for this metric.",
                        "Confirm the metric code is allowlisted.",
                    ],
                    "facts": [],
                    "hypotheses": [],
                    "insufficient_data": True,
                    "metric": bundle.get("metric_code"),
                    "provider": "demo",
                    "tools_used": bundle.get("tools_used", []),
                },
                explanation="DemoAIProvider Metric Story: no retrieved facts to narrate.",
                sources=[],
                requires_confirmation=False,
            )

        cmp = (bundle.get("comparisons") or [])[0]
        current = bundle["current_period"]
        prior = bundle["prior_period"]
        code = cmp["code"]
        delta_txt = format_delta(cmp["delta"], cmp["unit"], cmp.get("delta_pct"))
        what_changed = (
            f"{cmp['name']} moved {delta_txt} from "
            f"{format_metric_value(cmp['prior']['value'], cmp['unit'])} "
            f"({prior['start']}–{prior['end']}) to "
            f"{format_metric_value(cmp['current']['value'], cmp['unit'])} "
            f"({current['start']}–{current['end']})."
        )

        dims = bundle.get("dimensions") or []
        dim_facts: list[dict[str, Any]] = []
        hypotheses: list[dict[str, Any]] = []
        for dim in dims[:5]:
            dim_text = (
                f"Dimension '{dim['dimension_key']}': "
                f"{format_metric_value(dim['prior_value'], cmp['unit'])} → "
                f"{format_metric_value(dim['current_value'], cmp['unit'])} "
                f"(Δ {format_metric_value(dim['delta'], cmp['unit'])})."
            )
            dim_facts.append(
                {
                    "text": dim_text,
                    "claim": claim_link(code, current["start"], current["end"]),
                    "dimension_key": dim["dimension_key"],
                    "delta": dim["delta"],
                }
            )

        if dims:
            top = dims[0]
            hypotheses.append(
                {
                    "text": (
                        f"Dimension '{top['dimension_key']}' shows the largest absolute change "
                        f"and may help explain the {cmp['name']} movement — hypothesis only."
                    ),
                    "claim": claim_link(code, current["start"], current["end"]),
                }
            )
        else:
            hypotheses.append(
                {
                    "text": (
                        "No dimensional breakdown was available; investigate raw dataset rows."
                    ),
                    "claim": claim_link(code, current["start"], current["end"]),
                }
            )

        investigate = [
            f"Drill {code} rows for {current['start']}–{current['end']}.",
            f"Compare the same metric for {prior['start']}–{prior['end']}.",
        ]
        if dims:
            investigate.append(
                f"Inspect dimension '{dims[0]['dimension_key']}' contribution and source mapping."
            )
        investigate.append(
            "Do not treat hypotheses as certified accounting or forecasting advice."
        )

        facts_out = [
            {
                "text": what_changed,
                "claim": claim_link(code, current["start"], current["end"]),
            },
            *dim_facts,
        ]

        return AIResponseStub(
            result={
                "title": f"Metric Story: {cmp['name']}",
                "what_changed": what_changed,
                "dimensions": [
                    {
                        **d,
                        "claim": claim_link(code, current["start"], current["end"]),
                    }
                    for d in dims
                ],
                "investigate_next": investigate,
                "facts": facts_out,
                "hypotheses": hypotheses,
                "insufficient_data": False,
                "metric": code,
                "date_range": current,
                "prior_period": prior,
                "provider": "demo",
                "tools_used": bundle.get("tools_used", []),
            },
            explanation=(
                "Metric Story differentiator: every claim links to a retrieved metric and "
                "date range. No fabricated figures."
            ),
            sources=[AISourceStub(**s) for s in sources_from_facts(bundle.get("facts") or [])],
            requires_confirmation=False,
        )


def _bundle(request: AIRequestStub) -> dict[str, Any]:
    opts = request.options or {}
    bundle = opts.get("_tool_bundle")
    if isinstance(bundle, dict):
        return bundle
    return {
        "insufficient_data": True,
        "reason": "No metric tool results were attached to this request.",
        "facts": [],
        "tools_used": [],
    }
