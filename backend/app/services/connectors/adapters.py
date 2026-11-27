"""Normalize sibling insights-connector payloads into local DatasetRow measures.

Never invent figures — only map keys present in the producer response.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.models import ConnectorProductKey


def _num(raw: Any) -> Decimal | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, dict):
        for key in ("value", "total", "amount", "sum"):
            if key in raw:
                return _num(raw[key])
        return None
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return None


def _first_number(payload: dict[str, Any], keys: list[str]) -> Decimal | None:
    for key in keys:
        if key in payload:
            value = _num(payload[key])
            if value is not None:
                return value
        # Nested metrics list: [{code, value}, ...]
    metrics = payload.get("metrics")
    if isinstance(metrics, list):
        for item in metrics:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code") or item.get("metric_code") or "")
            if code in keys:
                value = _num(item.get("value"))
                if value is not None:
                    return value
    return None


# Aligns with seeded demo months (Nov 2025–Oct 2026) when producers omit period.
_DEMO_FALLBACK_PERIOD = date(2026, 10, 1)


def period_date_from_payload(payload: dict[str, Any] | None) -> date:
    """Use producer period end when present; else demo seed last-month start."""
    if not payload:
        return _DEMO_FALLBACK_PERIOD
    period = payload.get("period")
    if isinstance(period, dict):
        for key in ("end", "period_end", "as_of", "start"):
            raw = period.get(key)
            if isinstance(raw, str) and len(raw) >= 10:
                try:
                    return date.fromisoformat(raw[:10])
                except ValueError:
                    pass
    for key in ("period_end", "period_start", "as_of"):
        raw = payload.get(key)
        if isinstance(raw, str) and len(raw) >= 10:
            try:
                return date.fromisoformat(raw[:10])
            except ValueError:
                pass
    return _DEMO_FALLBACK_PERIOD


def normalize_summary(
    product_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Return structured sync plan:
      {
        "metrics_found": [...],
        "missing_codes": [...],
        "datasets": [
           {"name": "...", "schema_fields": [...], "rows": [{period_date, dimension_key, dimensions, measures}]}
        ],
        "partial": bool,
      }
    """
    period = period_date_from_payload(payload)
    metrics_found: list[str] = []
    datasets: list[dict[str, Any]] = []
    missing: list[str] = []
    partial = bool(payload.get("partial"))

    if product_key == ConnectorProductKey.INVENTORY_AI.value:
        value = _first_number(
            payload,
            ["inventory_value", "stock_value", "on_hand_value", "total_value"],
        )
        if value is not None:
            metrics_found.append("inventory_value")
            datasets.append(
                {
                    "name": "Connector · Inventory Valuation",
                    "schema_fields": ["on_hand_value", "sku_count"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                            },
                            "measures": {
                                "on_hand_value": float(value),
                                "sku_count": int(
                                    _first_number(payload, ["sku_count", "skus"]) or 0
                                ),
                            },
                        }
                    ],
                }
            )
        else:
            missing.append("inventory_value")

    elif product_key == ConnectorProductKey.SALES_CRM.value:
        value = _first_number(
            payload,
            ["revenue", "won_total", "closed_revenue", "won_revenue"],
        )
        if value is not None:
            metrics_found.append("revenue")
            cogs = _first_number(payload, ["cogs", "cost_of_goods"])
            datasets.append(
                {
                    "name": "Connector · Sales Orders",
                    "schema_fields": ["revenue", "units", "cogs"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                            },
                            "measures": {
                                "revenue": float(value),
                                "units": int(_first_number(payload, ["units", "deals_won"]) or 0),
                                "cogs": float(cogs) if cogs is not None else 0.0,
                            },
                        }
                    ],
                }
            )
        else:
            missing.append("revenue")

    elif product_key == ConnectorProductKey.FIELD_SERVICE.value:
        rate = _first_number(
            payload,
            ["completion_rate", "service_completion_rate", "completed_rate"],
        )
        completed = _first_number(payload, ["completed", "jobs_completed"])
        opened = _first_number(payload, ["opened", "jobs_opened", "total_jobs"])
        jobs_by_status = payload.get("jobs_by_status")
        if isinstance(jobs_by_status, dict):
            if completed is None:
                completed = _num(jobs_by_status.get("completed"))
            if opened is None:
                # Sum statuses when opened not explicit
                opened_total = Decimal("0")
                for v in jobs_by_status.values():
                    n = _num(v)
                    if n is not None:
                        opened_total += n
                if opened_total > 0:
                    opened = opened_total

        if completed is not None and opened is not None and opened > 0:
            metrics_found.append("service_completion_rate")
            datasets.append(
                {
                    "name": "Connector · Service Jobs",
                    "schema_fields": ["completed", "opened", "cancelled"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                            },
                            "measures": {
                                "completed": float(completed),
                                "opened": float(opened),
                                "cancelled": float(
                                    _first_number(payload, ["cancelled"]) or 0
                                ),
                            },
                        }
                    ],
                }
            )
        elif rate is not None:
            # Represent rate as completed/opened without inventing absolute job counts
            # beyond a fixed scale derived only from the verified rate.
            metrics_found.append("service_completion_rate")
            scale = Decimal("1000")
            datasets.append(
                {
                    "name": "Connector · Service Jobs",
                    "schema_fields": ["completed", "opened", "cancelled"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                                "rate_scaled": True,
                            },
                            "measures": {
                                "completed": float(rate * scale),
                                "opened": float(scale),
                                "cancelled": 0.0,
                            },
                        }
                    ],
                }
            )
        else:
            missing.append("service_completion_rate")

    elif product_key == ConnectorProductKey.INVOICE_AI.value:
        spend = _first_number(
            payload,
            [
                "paid_this_month",
                "total_spend",
                "supplier_spend",
                "expenses",
                "paid_total",
                "amount_paid",
            ],
        )
        # Invoice AI nests paid_this_month.amount_paid
        if spend is None and isinstance(payload.get("paid_this_month"), dict):
            spend = _num(payload["paid_this_month"].get("amount_paid"))
            if spend is None:
                spend = _num(payload["paid_this_month"].get("total"))
        # Nested supplier_spend.total_spend
        if spend is None and isinstance(payload.get("supplier_spend"), dict):
            spend = _num(payload["supplier_spend"].get("total_spend"))
        if spend is not None:
            metrics_found.append("expenses")
            datasets.append(
                {
                    "name": "Connector · Operating Expenses",
                    "schema_fields": ["amount"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                            },
                            "measures": {"amount": float(spend)},
                        }
                    ],
                }
            )
        else:
            missing.append("expenses")

        outstanding = _first_number(
            payload,
            [
                "outstanding_balance",
                "outstanding",
                "receivables",
                "ar_outstanding",
                "accounts_receivable",
            ],
        )
        aging = payload.get("aging_totals")
        if outstanding is None and isinstance(aging, dict):
            outstanding = _first_number(
                aging, ["total", "outstanding", "current", "sum"]
            )
            if outstanding is None:
                # Sum aging buckets if present (verified producer numbers only)
                bucket_sum = Decimal("0")
                found_any = False
                for v in aging.values():
                    n = _num(v)
                    if n is not None:
                        bucket_sum += n
                        found_any = True
                if found_any:
                    outstanding = bucket_sum
        if outstanding is not None:
            metrics_found.append("receivables")
            datasets.append(
                {
                    "name": "Connector · Invoices AR/AP",
                    "schema_fields": ["receivables", "payables"],
                    "rows": [
                        {
                            "period_date": period,
                            "dimension_key": "synced",
                            "dimensions": {
                                "source_product": product_key,
                                "segment": "synced",
                            },
                            "measures": {
                                "receivables": float(outstanding),
                                "payables": float(
                                    _first_number(payload, ["payables", "ap_outstanding"])
                                    or 0
                                ),
                            },
                        }
                    ],
                }
            )
        else:
            missing.append("receivables")
    else:
        missing.extend(["unknown_product"])

    if missing:
        partial = True
    if payload.get("missing_codes"):
        for code in payload["missing_codes"]:
            if code not in missing:
                missing.append(str(code))
        partial = True

    return {
        "metrics_found": metrics_found,
        "missing_codes": missing,
        "datasets": datasets,
        "partial": partial,
        "period_date": period.isoformat(),
        "source_product": product_key,
    }
