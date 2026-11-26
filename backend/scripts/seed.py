"""
Seed Business Insights demo data (Milestone 1).

Creates:
- Demo organization + secondary empty org (tenant isolation demos)
- ≥2 roles: admin + analyst (+ viewer)
- 5 datasets with 12 months of fictional monthly rows
- 6 metric definitions + monthly MetricSnapshot values
- Sample dashboard, alert rule, saved report, audit event

Fictional data only — never real customer data.

Run (from backend/ with venv active):
  alembic upgrade head
  python -m scripts.seed
"""

from __future__ import annotations

import calendar
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import delete

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    AlertRule,
    AuditEvent,
    Dashboard,
    DashboardWidget,
    DataSource,
    DataSourceKind,
    Dataset,
    DatasetRow,
    ImportJob,
    ImportJobStatus,
    ImportMapping,
    MetricDefinition,
    MetricSnapshot,
    Organization,
    SavedReport,
    User,
    UserRole,
)

# Stable demo IDs for docs/tests
ORG_ID = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
OTHER_ORG_ID = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ADMIN_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
ANALYST_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")
VIEWER_ID = uuid.UUID("33333333-3333-4333-8333-333333333333")
OTHER_ADMIN_ID = uuid.UUID("44444444-4444-4444-8444-444444444444")


def _month_starts(end: date, months: int = 12) -> list[date]:
    """Return first-of-month dates ending at `end`'s month, oldest first."""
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


def _month_end(d: date) -> date:
    last = calendar.monthrange(d.year, d.month)[1]
    return date(d.year, d.month, last)


def _clear_org(db, org_id: uuid.UUID) -> None:
    # Children first where FKs require it; CASCADE covers most, but be explicit for re-seed.
    for model in (
        AuditEvent,
        MetricSnapshot,
        AlertRule,
        SavedReport,
        DashboardWidget,
        Dashboard,
        ImportMapping,
        ImportJob,
        DatasetRow,
        Dataset,
        DataSource,
        MetricDefinition,
        User,
        Organization,
    ):
        if model is Organization:
            db.execute(delete(Organization).where(Organization.id == org_id))
        elif hasattr(model, "organization_id"):
            db.execute(delete(model).where(model.organization_id == org_id))  # type: ignore[attr-defined]
    db.flush()


def seed() -> None:
    settings = get_settings()
    months = _month_starts(date(2026, 10, 1), 12)
    password_hash = hash_password(settings.demo_user_password)

    with SessionLocal() as db:
        existing = db.get(Organization, ORG_ID)
        if existing:
            print("Re-seeding: clearing existing demo organizations…")
            _clear_org(db, ORG_ID)
            _clear_org(db, OTHER_ORG_ID)
            db.commit()

        org = Organization(
            id=ORG_ID,
            name="Northwind Insights Demo",
            slug="northwind-insights",
            is_active=True,
        )
        other_org = Organization(
            id=OTHER_ORG_ID,
            name="Acme Analytics Sandbox",
            slug="acme-sandbox",
            is_active=True,
        )
        db.add_all([org, other_org])
        db.flush()  # ensure orgs exist before org-scoped FKs

        admin = User(
            id=ADMIN_ID,
            organization_id=ORG_ID,
            email=settings.demo_user_email.lower(),
            display_name="Dana Admin",
            password_hash=password_hash,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        analyst = User(
            id=ANALYST_ID,
            organization_id=ORG_ID,
            email=settings.demo_analyst_email.lower(),
            display_name="Alex Analyst",
            password_hash=hash_password(settings.demo_analyst_password),
            role=UserRole.ANALYST.value,
            is_active=True,
        )
        viewer = User(
            id=VIEWER_ID,
            organization_id=ORG_ID,
            email="viewer@insights.example.com",
            display_name="Vera Viewer",
            password_hash=hash_password("demo"),
            role=UserRole.VIEWER.value,
            is_active=True,
        )
        other_admin = User(
            id=OTHER_ADMIN_ID,
            organization_id=OTHER_ORG_ID,
            email="admin@acme-sandbox.example.com",
            display_name="Casey Contoso",
            password_hash=hash_password("demo"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        db.add_all([admin, analyst, viewer, other_admin])
        db.flush()

        source = DataSource(
            id=uuid.uuid4(),
            organization_id=ORG_ID,
            name="Seeded Demo Warehouse",
            kind=DataSourceKind.SEED.value,
            description="Fictional multi-domain seed used for Milestone 1 demos.",
            config={"origin": "scripts.seed", "months": 12},
        )
        db.add(source)
        db.flush()

        dataset_specs = [
            {
                "name": "Sales Orders",
                "description": "Monthly fictional order revenue and units by channel.",
                "schema_fields": ["period", "channel", "revenue", "units", "cogs"],
                "channels": ["web", "retail", "partner"],
                "builder": lambda i, ch: {
                    "revenue": round(42000 + i * 1800 + {"web": 9000, "retail": 5000, "partner": 2500}[ch], 2),
                    "units": 320 + i * 12 + {"web": 40, "retail": 25, "partner": 10}[ch],
                    "cogs": round(18000 + i * 700 + {"web": 3500, "retail": 2200, "partner": 1100}[ch], 2),
                },
            },
            {
                "name": "Operating Expenses",
                "description": "Monthly fictional opex by category.",
                "schema_fields": ["period", "category", "amount"],
                "channels": ["payroll", "marketing", "facilities", "software"],
                "builder": lambda i, ch: {
                    "amount": round(8000 + i * 220 + {"payroll": 18000, "marketing": 4500, "facilities": 3200, "software": 1400}[ch], 2),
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

        datasets: list[Dataset] = []
        for spec in dataset_specs:
            ds = Dataset(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                data_source_id=source.id,
                name=spec["name"],
                description=spec["description"],
                schema_fields=spec["schema_fields"],
                row_count=0,
                is_archived=False,
            )
            db.add(ds)
            db.flush()
            row_count = 0
            for i, period in enumerate(months):
                for ch in spec["channels"]:
                    measures = spec["builder"](i, ch)
                    db.add(
                        DatasetRow(
                            id=uuid.uuid4(),
                            organization_id=ORG_ID,
                            dataset_id=ds.id,
                            period_date=period,
                            dimension_key=ch,
                            dimensions={"segment": ch},
                            measures=measures,
                        )
                    )
                    row_count += 1
            ds.row_count = row_count
            datasets.append(ds)

        # Seed import job + mapping stub (completed seed import — not CSV wizard)
        import_job = ImportJob(
            id=uuid.uuid4(),
            organization_id=ORG_ID,
            dataset_id=datasets[0].id,
            created_by_user_id=ADMIN_ID,
            status=ImportJobStatus.COMPLETED.value,
            source_filename="seed://sales_orders",
            summary={"rows_imported": datasets[0].row_count, "invalid_rows": 0},
        )
        db.add(import_job)
        db.flush()
        db.add(
            ImportMapping(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                import_job_id=import_job.id,
                column_map={"period": "period_date", "channel": "segment", "revenue": "revenue"},
                preview_rows=[{"period": "2026-01-01", "channel": "web", "revenue": 51000}],
            )
        )

        metric_defs = [
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="revenue",
                name="Revenue",
                description="Sum of sales order revenue across channels.",
                formula="SUM(sales_orders.revenue)",
                source_fields=["sales_orders.revenue"],
                unit="currency",
                caveats="Demo seed only; not connected to live sales systems.",
                refresh_cadence="monthly",
                is_active=True,
            ),
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="expenses",
                name="Operating Expenses",
                description="Sum of operating expense amounts.",
                formula="SUM(operating_expenses.amount)",
                source_fields=["operating_expenses.amount"],
                unit="currency",
                caveats="Excludes one-time capital purchases in this demo.",
                refresh_cadence="monthly",
                is_active=True,
            ),
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="gross_margin",
                name="Gross Margin",
                description="(Revenue - COGS) / Revenue.",
                formula="(SUM(revenue) - SUM(cogs)) / SUM(revenue)",
                source_fields=["sales_orders.revenue", "sales_orders.cogs"],
                unit="ratio",
                caveats="Only available when cost data exists in the sales dataset.",
                refresh_cadence="monthly",
                is_active=True,
            ),
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="receivables",
                name="Accounts Receivable",
                description="Month-end AR balance.",
                formula="LAST(invoices.receivables)",
                source_fields=["invoices_ar_ap.receivables"],
                unit="currency",
                caveats="Point-in-time balance, not cash collections.",
                refresh_cadence="monthly",
                is_active=True,
            ),
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="inventory_value",
                name="Inventory Value",
                description="Sum of on-hand inventory value across warehouses.",
                formula="SUM(inventory_valuation.on_hand_value)",
                source_fields=["inventory_valuation.on_hand_value"],
                unit="currency",
                caveats="Uses seeded valuation; not live WMS.",
                refresh_cadence="monthly",
                is_active=True,
            ),
            MetricDefinition(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                code="service_completion_rate",
                name="Service Completion Rate",
                description="Completed jobs / opened jobs.",
                formula="SUM(completed) / SUM(opened)",
                source_fields=["service_jobs.completed", "service_jobs.opened"],
                unit="ratio",
                caveats="Cancelled jobs are excluded from the denominator in this demo formula.",
                refresh_cadence="monthly",
                is_active=True,
            ),
        ]
        db.add_all(metric_defs)
        db.flush()
        metrics_by_code = {m.code: m for m in metric_defs}

        # Deterministic monthly snapshots from seed formulas
        for i, period in enumerate(months):
            period_end = _month_end(period)
            revenue = Decimal("0")
            cogs = Decimal("0")
            expenses = Decimal("0")
            inventory = Decimal("0")
            completed = 0
            opened = 0
            receivables = Decimal("0")

            # Rebuild from same builders used above
            sales_spec = dataset_specs[0]
            for ch in sales_spec["channels"]:
                m = sales_spec["builder"](i, ch)
                revenue += Decimal(str(m["revenue"]))
                cogs += Decimal(str(m["cogs"]))
            opex_spec = dataset_specs[1]
            for ch in opex_spec["channels"]:
                expenses += Decimal(str(opex_spec["builder"](i, ch)["amount"]))
            inv_spec = dataset_specs[2]
            for ch in inv_spec["channels"]:
                inventory += Decimal(str(inv_spec["builder"](i, ch)["on_hand_value"]))
            ar_spec = dataset_specs[3]
            receivables = Decimal(str(ar_spec["builder"](i, "total")["receivables"]))
            svc_spec = dataset_specs[4]
            for ch in svc_spec["channels"]:
                sm = svc_spec["builder"](i, ch)
                completed += int(sm["completed"])
                opened += int(sm["opened"])

            margin = (revenue - cogs) / revenue if revenue else Decimal("0")
            completion = Decimal(completed) / Decimal(opened) if opened else Decimal("0")

            values = {
                "revenue": revenue,
                "expenses": expenses,
                "gross_margin": margin.quantize(Decimal("0.0001")),
                "receivables": receivables,
                "inventory_value": inventory,
                "service_completion_rate": completion.quantize(Decimal("0.0001")),
            }
            for code, value in values.items():
                db.add(
                    MetricSnapshot(
                        id=uuid.uuid4(),
                        organization_id=ORG_ID,
                        metric_definition_id=metrics_by_code[code].id,
                        period_start=period,
                        period_end=period_end,
                        value=value,
                        dimensions={},
                        computed_at=datetime.now(timezone.utc),
                    )
                )

        dashboard = Dashboard(
            id=uuid.uuid4(),
            organization_id=ORG_ID,
            name="Executive Overview",
            description="Default demo dashboard (widgets Coming Soon on web).",
            default_date_range_days=90,
            layout={"columns": 2},
            is_default=True,
        )
        db.add(dashboard)
        db.flush()
        for pos, code in enumerate(
            ["revenue", "expenses", "gross_margin", "receivables", "inventory_value", "service_completion_rate"]
        ):
            db.add(
                DashboardWidget(
                    id=uuid.uuid4(),
                    organization_id=ORG_ID,
                    dashboard_id=dashboard.id,
                    metric_definition_id=metrics_by_code[code].id,
                    title=metrics_by_code[code].name,
                    widget_type="kpi",
                    config={"metric_code": code},
                    position=pos,
                    is_visible=True,
                )
            )

        db.add(
            SavedReport(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                name="Trailing 12 Revenue & Margin",
                description="Seeded saved report stub.",
                metric_codes=["revenue", "gross_margin"],
                filters={"range": "trailing_12_months"},
                created_by_user_id=ANALYST_ID,
            )
        )
        db.add(
            AlertRule(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                name="High expenses threshold",
                metric_definition_id=metrics_by_code["expenses"].id,
                condition="above",
                threshold=Decimal("45000.0000"),
                is_active=True,
                config={"notify": "in_app"},
            )
        )
        db.add(
            AuditEvent(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                actor_user_id=ADMIN_ID,
                action="seed.completed",
                entity_type="organization",
                entity_id=ORG_ID,
                details={
                    "datasets": 5,
                    "metric_definitions": 6,
                    "months": 12,
                },
            )
        )

        # Minimal second-tenant dataset so cross-org tests have a foreign id
        other_source = DataSource(
            id=uuid.uuid4(),
            organization_id=OTHER_ORG_ID,
            name="Acme Seed",
            kind=DataSourceKind.SEED.value,
            description="Other-tenant seed for isolation tests.",
            config={},
        )
        db.add(other_source)
        db.flush()
        other_ds = Dataset(
            id=uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
            organization_id=OTHER_ORG_ID,
            data_source_id=other_source.id,
            name="Acme Private Sales",
            description="Should never appear for Northwind users.",
            schema_fields=["period", "revenue"],
            row_count=1,
            is_archived=False,
        )
        db.add(other_ds)
        db.add(
            DatasetRow(
                id=uuid.uuid4(),
                organization_id=OTHER_ORG_ID,
                dataset_id=other_ds.id,
                period_date=months[-1],
                dimension_key="all",
                dimensions={},
                measures={"revenue": 999999.99},
            )
        )

        db.commit()

        print("Seed complete.")
        print(f"  Org: {org.name} ({ORG_ID})")
        print(
            f"  Users: {settings.demo_user_email} (admin), "
            f"{settings.demo_analyst_email} (analyst), "
            "viewer@insights.example.com (viewer)"
        )
        print("  Password for all demo users: demo")
        print("  Datasets: 5 | Metric definitions: 6 | Months: 12")
        print(f"  Other org (tenant tests): {other_org.name}")


def main() -> None:
    seed()


if __name__ == "__main__":
    main()
