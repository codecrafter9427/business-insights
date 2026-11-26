"""Allowlisted, typed metric tools for AI.

Deterministic KPI retrieval only — never mutate business records.
AI providers may explain these results; they must not invent figures.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.services.kpi_engine import (
    METRIC_SOURCES,
    compute_kpi,
    compute_metric_value,
    load_dataset_rows,
)
from app.services.seed_math import SEED_MONTHS, month_end

# Natural-language aliases → allowlisted metric codes
METRIC_ALIASES: dict[str, tuple[str, ...]] = {
    "revenue": ("revenue", "sales", "income", "top line"),
    "expenses": ("expense", "expenses", "opex", "operating expense", "spending", "costs"),
    "gross_margin": ("gross margin", "margin", "gross profit", "profitability"),
    "receivables": ("receivable", "receivables", "ar", "accounts receivable"),
    "inventory_value": ("inventory", "inventory value", "stock value", "on hand value"),
    "service_completion_rate": (
        "service completion",
        "completion rate",
        "job completion",
        "service rate",
        "completed jobs",
    ),
}

ALLOWLISTED_TOOLS = (
    "get_metric",
    "compare_periods",
    "dimension_breakdown",
    "list_metrics",
)


@dataclass(frozen=True)
class MetricFact:
    code: str
    name: str
    value: float
    unit: str
    period_start: str
    period_end: str
    row_count: int
    metric_definition_id: str
    formula: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PeriodComparison:
    code: str
    name: str
    unit: str
    current: MetricFact
    prior: MetricFact
    delta: float
    delta_pct: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "unit": self.unit,
            "current": self.current.to_dict(),
            "prior": self.prior.to_dict(),
            "delta": self.delta,
            "delta_pct": self.delta_pct,
            "current_period": {
                "start": self.current.period_start,
                "end": self.current.period_end,
            },
            "prior_period": {
                "start": self.prior.period_start,
                "end": self.prior.period_end,
            },
        }


@dataclass(frozen=True)
class DimensionSlice:
    dimension_key: str
    current_value: float
    prior_value: float
    delta: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _dec_to_float(value: Decimal) -> float:
    return float(value)


def default_seed_range() -> tuple[date, date]:
    start = SEED_MONTHS[0]
    end = month_end(SEED_MONTHS[-1])
    return start, end


def default_latest_period() -> tuple[date, date]:
    """Latest seeded month as a closed period."""
    period = SEED_MONTHS[-1]
    return period, month_end(period)


def _is_full_calendar_month(start: date, end: date) -> bool:
    return start.day == 1 and end == month_end(start)


def prior_equal_period(start: date, end: date) -> tuple[date, date]:
    """Prior window of equal length; calendar months map to the previous month."""
    if _is_full_calendar_month(start, end):
        if start.month == 1:
            prior_start = date(start.year - 1, 12, 1)
        else:
            prior_start = date(start.year, start.month - 1, 1)
        return prior_start, month_end(prior_start)

    span = (end - start).days + 1
    prior_end = start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=span - 1)
    return prior_start, prior_end


def parse_date(value: Any, fallback: date) -> date:
    if value is None or value == "":
        return fallback
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def resolve_period(
    options: dict[str, Any] | None,
    *,
    default: tuple[date, date] | None = None,
) -> tuple[date, date]:
    opts = options or {}
    base_start, base_end = default or default_seed_range()
    start = parse_date(opts.get("start_date") or opts.get("period_start"), base_start)
    end = parse_date(opts.get("end_date") or opts.get("period_end"), base_end)
    if end < start:
        start, end = end, start
    return start, end


def detect_metric_code(text: str, options: dict[str, Any] | None = None) -> str | None:
    opts = options or {}
    explicit = opts.get("metric_code") or opts.get("metric")
    if explicit:
        code = str(explicit).strip().lower()
        return code if code in METRIC_SOURCES else None

    lowered = text.lower()
    # Longer aliases first to prefer specific matches
    ranked: list[tuple[int, str]] = []
    for code, aliases in METRIC_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                ranked.append((len(alias), code))
    if not ranked:
        return None
    ranked.sort(reverse=True)
    return ranked[0][1]


def detect_relative_periods(text: str) -> tuple[date, date] | None:
    """Optional NL hints for last/previous month using seed months."""
    lowered = text.lower()
    if "last month" in lowered or "latest month" in lowered or "this month" in lowered:
        return default_latest_period()
    if "previous month" in lowered or "prior month" in lowered:
        period = SEED_MONTHS[-2]
        return period, month_end(period)
    # Explicit YYYY-MM
    match = re.search(r"(20\d{2})-(\d{2})", text)
    if match:
        year, month = int(match.group(1)), int(match.group(2))
        try:
            start = date(year, month, 1)
            return start, month_end(start)
        except ValueError:
            return None
    return None


def get_metric(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    start: date,
    end: date,
) -> MetricFact | None:
    if code not in METRIC_SOURCES:
        return None
    result = compute_kpi(db, organization_id, code, start, end)
    if result is None:
        return None
    return MetricFact(
        code=result.code,
        name=result.name,
        value=_dec_to_float(result.value),
        unit=result.unit,
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        row_count=result.row_count,
        metric_definition_id=result.metric_definition_id,
        formula=result.formula,
    )


def compare_periods(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    current_start: date,
    current_end: date,
    prior_start: date,
    prior_end: date,
) -> PeriodComparison | None:
    current = get_metric(db, organization_id, code, current_start, current_end)
    prior = get_metric(db, organization_id, code, prior_start, prior_end)
    if current is None or prior is None:
        return None
    delta = current.value - prior.value
    delta_pct: float | None
    if prior.value == 0:
        delta_pct = None
    else:
        delta_pct = round(delta / abs(prior.value), 4)
    return PeriodComparison(
        code=current.code,
        name=current.name,
        unit=current.unit,
        current=current,
        prior=prior,
        delta=round(delta, 4),
        delta_pct=delta_pct,
    )


def dimension_breakdown(
    db: Session,
    organization_id: uuid.UUID,
    code: str,
    current_start: date,
    current_end: date,
    prior_start: date,
    prior_end: date,
) -> list[DimensionSlice]:
    """Compare metric contribution by dimension_key across two periods."""
    if code not in METRIC_SOURCES:
        return []
    meta = METRIC_SOURCES[code]
    current_rows = load_dataset_rows(
        db, organization_id, meta["dataset"], current_start, current_end
    )
    prior_rows = load_dataset_rows(
        db, organization_id, meta["dataset"], prior_start, prior_end
    )

    def by_dim(rows: list) -> dict[str, Decimal]:
        buckets: dict[str, list] = {}
        for row in rows:
            buckets.setdefault(row.dimension_key, []).append(row)
        out: dict[str, Decimal] = {}
        for key, group in buckets.items():
            value, _ = compute_metric_value(group, code)
            out[key] = value
        return out

    current_map = by_dim(current_rows)
    prior_map = by_dim(prior_rows)
    keys = sorted(set(current_map) | set(prior_map))
    slices: list[DimensionSlice] = []
    for key in keys:
        cur = _dec_to_float(current_map.get(key, Decimal("0")))
        pri = _dec_to_float(prior_map.get(key, Decimal("0")))
        slices.append(
            DimensionSlice(
                dimension_key=key,
                current_value=cur,
                prior_value=pri,
                delta=round(cur - pri, 4),
            )
        )
    slices.sort(key=lambda s: abs(s.delta), reverse=True)
    return slices


def list_allowlisted_metrics() -> list[dict[str, str]]:
    return [
        {"code": code, "dataset": meta["dataset"], "mode": meta["mode"]}
        for code, meta in METRIC_SOURCES.items()
    ]


def build_ask_tool_bundle(
    db: Session,
    organization_id: uuid.UUID,
    question: str,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run allowlisted tools for an NL metrics question."""
    opts = options or {}
    code = detect_metric_code(question, opts)
    nl_period = detect_relative_periods(question)
    if nl_period and not (opts.get("start_date") or opts.get("end_date")):
        start, end = nl_period
    else:
        start, end = resolve_period(opts)

    if code is None:
        return {
            "tool": "get_metric",
            "insufficient_data": True,
            "reason": (
                "No allowlisted metric matched the question. "
                f"Supported codes: {', '.join(METRIC_SOURCES)}."
            ),
            "metric_code": None,
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
            "facts": [],
            "tools_used": ["list_metrics"],
            "available_metrics": list_allowlisted_metrics(),
        }

    fact = get_metric(db, organization_id, code, start, end)
    if fact is None or fact.row_count == 0:
        return {
            "tool": "get_metric",
            "insufficient_data": True,
            "reason": (
                f"No rows found for metric '{code}' in "
                f"{start.isoformat()}–{end.isoformat()}."
            ),
            "metric_code": code,
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
            "facts": [],
            "tools_used": ["get_metric"],
        }

    return {
        "tool": "get_metric",
        "insufficient_data": False,
        "reason": None,
        "metric_code": code,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "facts": [fact.to_dict()],
        "tools_used": ["get_metric"],
    }


def build_weekly_tool_bundle(
    db: Session,
    organization_id: uuid.UUID,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Period comparison across allowlisted metrics (monthly seed cadence)."""
    opts = options or {}
    if opts.get("start_date") or opts.get("end_date"):
        current_start, current_end = resolve_period(opts, default=default_latest_period())
    else:
        current_start, current_end = default_latest_period()
    prior_start, prior_end = prior_equal_period(current_start, current_end)

    comparisons: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []
    for code in METRIC_SOURCES:
        cmp = compare_periods(
            db,
            organization_id,
            code,
            current_start,
            current_end,
            prior_start,
            prior_end,
        )
        if cmp is None:
            continue
        if cmp.current.row_count == 0 and cmp.prior.row_count == 0:
            continue
        comparisons.append(cmp.to_dict())
        facts.append(cmp.current.to_dict())
        facts.append(cmp.prior.to_dict())

    insufficient = len(comparisons) == 0
    return {
        "tool": "compare_periods",
        "insufficient_data": insufficient,
        "reason": (
            "No metric rows available for the requested periods."
            if insufficient
            else None
        ),
        "current_period": {
            "start": current_start.isoformat(),
            "end": current_end.isoformat(),
        },
        "prior_period": {
            "start": prior_start.isoformat(),
            "end": prior_end.isoformat(),
        },
        "comparisons": comparisons,
        "facts": facts,
        "tools_used": ["compare_periods", "get_metric"],
        "cadence_note": (
            "Seed data is monthly; 'weekly summary' compares equal-length periods "
            "(default: latest month vs prior month)."
        ),
    }


def build_metric_story_bundle(
    db: Session,
    organization_id: uuid.UUID,
    input_text: str,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retrieve change + dimensional evidence for Metric Story."""
    opts = options or {}
    code = detect_metric_code(input_text, opts) or "revenue"
    if opts.get("start_date") or opts.get("end_date"):
        current_start, current_end = resolve_period(opts, default=default_latest_period())
    else:
        current_start, current_end = default_latest_period()
    prior_start, prior_end = prior_equal_period(current_start, current_end)

    if code not in METRIC_SOURCES:
        return {
            "tool": "metric_story",
            "insufficient_data": True,
            "reason": f"Metric '{code}' is not allowlisted.",
            "metric_code": code,
            "facts": [],
            "comparisons": [],
            "dimensions": [],
            "tools_used": ["list_metrics"],
        }

    cmp = compare_periods(
        db,
        organization_id,
        code,
        current_start,
        current_end,
        prior_start,
        prior_end,
    )
    dims = dimension_breakdown(
        db,
        organization_id,
        code,
        current_start,
        current_end,
        prior_start,
        prior_end,
    )

    if cmp is None or (cmp.current.row_count == 0 and cmp.prior.row_count == 0):
        return {
            "tool": "metric_story",
            "insufficient_data": True,
            "reason": (
                f"Insufficient data to build a Metric Story for '{code}' "
                f"across {prior_start.isoformat()}–{current_end.isoformat()}."
            ),
            "metric_code": code,
            "current_period": {
                "start": current_start.isoformat(),
                "end": current_end.isoformat(),
            },
            "prior_period": {
                "start": prior_start.isoformat(),
                "end": prior_end.isoformat(),
            },
            "facts": [],
            "comparisons": [],
            "dimensions": [],
            "tools_used": ["compare_periods", "dimension_breakdown"],
        }

    return {
        "tool": "metric_story",
        "insufficient_data": False,
        "reason": None,
        "metric_code": code,
        "current_period": {
            "start": current_start.isoformat(),
            "end": current_end.isoformat(),
        },
        "prior_period": {
            "start": prior_start.isoformat(),
            "end": prior_end.isoformat(),
        },
        "comparisons": [cmp.to_dict()],
        "dimensions": [d.to_dict() for d in dims],
        "facts": [cmp.current.to_dict(), cmp.prior.to_dict()],
        "tools_used": ["get_metric", "compare_periods", "dimension_breakdown"],
    }
