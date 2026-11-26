"""Alert rules + in-app threshold evaluation (no paid push)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from fastapi import APIRouter, Query

from app.core.deps import CurrentPrincipal, DbSession, RequireMutator
from app.core.errors import AppError
from app.models import AlertRule, MetricDefinition
from app.services.kpi_engine import compute_kpi
from app.services.seed_math import SEED_MONTHS, month_end

router = APIRouter()


class AlertRuleOut(BaseModel):
    id: str
    name: str
    metric_definition_id: str
    metric_code: str | None
    metric_name: str | None
    condition: str
    threshold: float
    is_active: bool
    config: dict[str, Any]


class AlertRuleListResponse(BaseModel):
    items: list[AlertRuleOut]
    page: int
    page_size: int
    total: int


class AlertRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    metric_code: str
    condition: str = Field(pattern="^(above|below)$")
    threshold: float
    is_active: bool = True
    config: dict[str, Any] = Field(default_factory=lambda: {"notify": "in_app"})


class AlertRulePatch(BaseModel):
    name: str | None = None
    condition: str | None = Field(default=None, pattern="^(above|below)$")
    threshold: float | None = None
    is_active: bool | None = None
    config: dict[str, Any] | None = None


class AlertFiring(BaseModel):
    rule_id: str
    rule_name: str
    metric_code: str
    metric_name: str
    condition: str
    threshold: float
    current_value: float
    unit: str
    period_start: str
    period_end: str
    triggered: bool
    message: str


class AlertEvaluateResponse(BaseModel):
    period_start: str
    period_end: str
    firings: list[AlertFiring]
    triggered_count: int


def _default_range() -> tuple[date, date]:
    return SEED_MONTHS[0], month_end(SEED_MONTHS[-1])


def _rule_out(rule: AlertRule, metric: MetricDefinition | None) -> AlertRuleOut:
    return AlertRuleOut(
        id=str(rule.id),
        name=rule.name,
        metric_definition_id=str(rule.metric_definition_id),
        metric_code=metric.code if metric else None,
        metric_name=metric.name if metric else None,
        condition=rule.condition,
        threshold=float(rule.threshold),
        is_active=rule.is_active,
        config=rule.config or {},
    )


def _load_metric_map(
    db: DbSession, organization_id: uuid.UUID
) -> dict[uuid.UUID, MetricDefinition]:
    rows = list(
        db.scalars(
            select(MetricDefinition).where(
                MetricDefinition.organization_id == organization_id
            )
        ).all()
    )
    return {m.id: m for m in rows}


@router.get("", response_model=AlertRuleListResponse)
def list_alert_rules(
    db: DbSession,
    principal: CurrentPrincipal,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> AlertRuleListResponse:
    rows = list(
        db.scalars(
            select(AlertRule)
            .where(AlertRule.organization_id == principal.organization_id)
            .order_by(AlertRule.name)
        ).all()
    )
    metrics = _load_metric_map(db, principal.organization_id)
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return AlertRuleListResponse(
        items=[_rule_out(r, metrics.get(r.metric_definition_id)) for r in page_rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post("", response_model=AlertRuleOut, status_code=201)
def create_alert_rule(
    body: AlertRuleCreate,
    db: DbSession,
    principal: RequireMutator,
) -> AlertRuleOut:
    metric = db.scalar(
        select(MetricDefinition).where(
            MetricDefinition.organization_id == principal.organization_id,
            MetricDefinition.code == body.metric_code,
            MetricDefinition.is_active.is_(True),
        )
    )
    if metric is None:
        raise AppError(404, "not_found", "Metric definition not found")
    rule = AlertRule(
        id=uuid.uuid4(),
        organization_id=principal.organization_id,
        name=body.name,
        metric_definition_id=metric.id,
        condition=body.condition,
        threshold=Decimal(str(body.threshold)),
        is_active=body.is_active,
        config=body.config or {"notify": "in_app"},
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_out(rule, metric)


@router.patch("/{rule_id}", response_model=AlertRuleOut)
def patch_alert_rule(
    rule_id: str,
    body: AlertRulePatch,
    db: DbSession,
    principal: RequireMutator,
) -> AlertRuleOut:
    try:
        rid = uuid.UUID(rule_id)
    except ValueError as exc:
        raise AppError(404, "not_found", "Alert rule not found") from exc
    rule = db.get(AlertRule, rid)
    if rule is None or rule.organization_id != principal.organization_id:
        raise AppError(404, "not_found", "Alert rule not found")
    if body.name is not None:
        rule.name = body.name
    if body.condition is not None:
        rule.condition = body.condition
    if body.threshold is not None:
        rule.threshold = Decimal(str(body.threshold))
    if body.is_active is not None:
        rule.is_active = body.is_active
    if body.config is not None:
        rule.config = body.config
    db.commit()
    db.refresh(rule)
    metric = db.get(MetricDefinition, rule.metric_definition_id)
    return _rule_out(rule, metric)


@router.get("/evaluate", response_model=AlertEvaluateResponse)
def evaluate_alerts(
    db: DbSession,
    principal: CurrentPrincipal,
    start_date: date | None = None,
    end_date: date | None = None,
) -> AlertEvaluateResponse:
    """Evaluate active threshold rules in-app (no push)."""
    default_start, default_end = _default_range()
    start = start_date or default_start
    end = end_date or default_end
    if end < start:
        raise AppError(400, "invalid_range", "end_date must be on or after start_date")

    rules = list(
        db.scalars(
            select(AlertRule).where(
                AlertRule.organization_id == principal.organization_id,
                AlertRule.is_active.is_(True),
            )
        ).all()
    )
    metrics = _load_metric_map(db, principal.organization_id)
    firings: list[AlertFiring] = []
    for rule in rules:
        metric = metrics.get(rule.metric_definition_id)
        if metric is None:
            continue
        result = compute_kpi(
            db, principal.organization_id, metric.code, start, end
        )
        if result is None:
            continue
        current = float(result.value)
        threshold = float(rule.threshold)
        if rule.condition == "above":
            triggered = current > threshold
            cmp_word = "above"
        else:
            triggered = current < threshold
            cmp_word = "below"
        message = (
            f"{metric.name} is {current:.4g} ({cmp_word} threshold {threshold:.4g})"
            if triggered
            else f"{metric.name} is within threshold ({current:.4g} vs {threshold:.4g})"
        )
        firings.append(
            AlertFiring(
                rule_id=str(rule.id),
                rule_name=rule.name,
                metric_code=metric.code,
                metric_name=metric.name,
                condition=rule.condition,
                threshold=threshold,
                current_value=current,
                unit=result.unit,
                period_start=start.isoformat(),
                period_end=end.isoformat(),
                triggered=triggered,
                message=message,
            )
        )
    firings.sort(key=lambda f: (not f.triggered, f.rule_name))
    return AlertEvaluateResponse(
        period_start=start.isoformat(),
        period_end=end.isoformat(),
        firings=firings,
        triggered_count=sum(1 for f in firings if f.triggered),
    )
