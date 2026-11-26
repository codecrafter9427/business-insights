"""Deterministic seed builders and expected KPI values (shared by seed + tests)."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from typing import Any


def month_starts(end: date, months: int = 12) -> list[date]:
    year, month = end.year, end.month
    out: list[date] = []
    for _ in range(months):
        out.append(date(year, month, 1))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    out.reverse()
    return out


def month_end(d: date) -> date:
    last = calendar.monthrange(d.year, d.month)[1]
    return date(d.year, d.month, last)


SEED_END = date(2026, 10, 1)
SEED_MONTHS = month_starts(SEED_END, 12)

DATASET_SPECS: list[dict[str, Any]] = [
    {
        "name": "Sales Orders",
        "description": "Monthly fictional order revenue and units by channel.",
        "schema_fields": ["period", "channel", "revenue", "units", "cogs"],
        "channels": ["web", "retail", "partner"],
        "builder": lambda i, ch: {
            "revenue": round(
                42000 + i * 1800 + {"web": 9000, "retail": 5000, "partner": 2500}[ch], 2
            ),
            "units": 320 + i * 12 + {"web": 40, "retail": 25, "partner": 10}[ch],
            "cogs": round(
                18000 + i * 700 + {"web": 3500, "retail": 2200, "partner": 1100}[ch], 2
            ),
        },
    },
    {
        "name": "Operating Expenses",
        "description": "Monthly fictional opex by category.",
        "schema_fields": ["period", "category", "amount"],
        "channels": ["payroll", "marketing", "facilities", "software"],
        "builder": lambda i, ch: {
            "amount": round(
                8000
                + i * 220
                + {
                    "payroll": 18000,
                    "marketing": 4500,
                    "facilities": 3200,
                    "software": 1400,
                }[ch],
                2,
            ),
        },
    },
    {
        "name": "Inventory Valuation",
        "description": "Month-end fictional on-hand inventory value.",
        "schema_fields": ["period", "warehouse", "on_hand_value", "sku_count"],
        "channels": ["east", "west"],
        "builder": lambda i, ch: {
            "on_hand_value": round(125000 + i * 1500 + (5000 if ch == "east" else 3200), 2),
            "sku_count": 180 + i + (12 if ch == "east" else 8),
        },
    },
    {
        "name": "Invoices AR/AP",
        "description": "Monthly fictional receivables and payables balances.",
        "schema_fields": ["period", "bucket", "receivables", "payables"],
        "channels": ["total"],
        "builder": lambda i, ch: {
            "receivables": round(38000 + i * 900 - (i % 3) * 1200, 2),
            "payables": round(22000 + i * 400 + (i % 4) * 800, 2),
        },
    },
    {
        "name": "Service Jobs",
        "description": "Monthly fictional field-service completion counts.",
        "schema_fields": ["period", "region", "completed", "opened", "cancelled"],
        "channels": ["north", "south"],
        "builder": lambda i, ch: {
            "completed": 40 + i * 2 + (5 if ch == "north" else 3),
            "opened": 48 + i * 2 + (6 if ch == "north" else 4),
            "cancelled": 2 + (i % 3),
        },
    },
]


def expected_kpis_for_month_index(i: int) -> dict[str, Decimal]:
    """Expected KPI values for a single seed month index (0..11)."""
    sales = DATASET_SPECS[0]
    opex = DATASET_SPECS[1]
    inv = DATASET_SPECS[2]
    ar = DATASET_SPECS[3]
    svc = DATASET_SPECS[4]

    revenue = Decimal("0")
    cogs = Decimal("0")
    for ch in sales["channels"]:
        m = sales["builder"](i, ch)
        revenue += Decimal(str(m["revenue"]))
        cogs += Decimal(str(m["cogs"]))

    expenses = Decimal("0")
    for ch in opex["channels"]:
        expenses += Decimal(str(opex["builder"](i, ch)["amount"]))

    inventory = Decimal("0")
    for ch in inv["channels"]:
        inventory += Decimal(str(inv["builder"](i, ch)["on_hand_value"]))

    receivables = Decimal(str(ar["builder"](i, "total")["receivables"]))

    completed = 0
    opened = 0
    for ch in svc["channels"]:
        sm = svc["builder"](i, ch)
        completed += int(sm["completed"])
        opened += int(sm["opened"])

    margin = (revenue - cogs) / revenue if revenue else Decimal("0")
    completion = Decimal(completed) / Decimal(opened) if opened else Decimal("0")

    return {
        "revenue": revenue,
        "expenses": expenses,
        "gross_margin": margin.quantize(Decimal("0.0001")),
        "receivables": receivables,
        "inventory_value": inventory,
        "service_completion_rate": completion.quantize(Decimal("0.0001")),
    }


def expected_kpis_for_range(
    start: date,
    end: date,
) -> dict[str, Decimal]:
    """Aggregate expected KPIs across seed months overlapping [start, end]."""
    indices = [
        i
        for i, period in enumerate(SEED_MONTHS)
        if period <= end and month_end(period) >= start
    ]
    if not indices:
        return {
            "revenue": Decimal("0"),
            "expenses": Decimal("0"),
            "gross_margin": Decimal("0"),
            "receivables": Decimal("0"),
            "inventory_value": Decimal("0"),
            "service_completion_rate": Decimal("0"),
        }

    revenue = Decimal("0")
    cogs = Decimal("0")
    expenses = Decimal("0")
    completed = 0
    opened = 0

    for i in indices:
        month = expected_kpis_for_month_index(i)
        # Recompute revenue/cogs for margin across range
        sales = DATASET_SPECS[0]
        for ch in sales["channels"]:
            m = sales["builder"](i, ch)
            revenue += Decimal(str(m["revenue"]))
            cogs += Decimal(str(m["cogs"]))
        expenses += month["expenses"]
        svc = DATASET_SPECS[4]
        for ch in svc["channels"]:
            sm = svc["builder"](i, ch)
            completed += int(sm["completed"])
            opened += int(sm["opened"])

    last = expected_kpis_for_month_index(indices[-1])
    margin = (revenue - cogs) / revenue if revenue else Decimal("0")
    completion = Decimal(completed) / Decimal(opened) if opened else Decimal("0")

    return {
        "revenue": revenue,
        "expenses": expenses,
        "gross_margin": margin.quantize(Decimal("0.0001")),
        "receivables": last["receivables"],
        "inventory_value": last["inventory_value"],
        "service_completion_rate": completion.quantize(Decimal("0.0001")),
    }
