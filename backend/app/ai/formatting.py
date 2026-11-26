"""Shared formatting helpers for AI narratives (no fabricated figures)."""

from __future__ import annotations

from typing import Any


def format_metric_value(value: float, unit: str) -> str:
    if unit == "ratio":
        return f"{value * 100:.2f}%"
    if unit == "currency":
        return f"${value:,.2f}"
    return f"{value:,.4g}"


def format_delta(delta: float, unit: str, delta_pct: float | None) -> str:
    sign = "+" if delta > 0 else ""
    pct = ""
    if delta_pct is not None:
        pct = f" ({sign}{delta_pct * 100:.2f}%)"
    return f"{sign}{format_metric_value(delta, unit)}{pct}"


def claim_link(metric_code: str, period_start: str, period_end: str) -> dict[str, str]:
    return {
        "metric_code": metric_code,
        "period_start": period_start,
        "period_end": period_end,
        "label": f"{metric_code} · {period_start} → {period_end}",
    }


def sources_from_facts(facts: list[dict[str, Any]]) -> list[dict[str, str]]:
    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for fact in facts:
        mid = str(fact.get("metric_definition_id") or fact.get("code") or "")
        if not mid or mid in seen:
            continue
        seen.add(mid)
        sources.append(
            {
                "type": "metric",
                "id": mid,
                "label": (
                    f"{fact.get('name', fact.get('code'))} "
                    f"({fact.get('period_start')}–{fact.get('period_end')})"
                ),
            }
        )
    return sources
