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

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    AlertRule,
    AuditEvent,
    ConnectorConnection,
    ConnectorCredential,
    ConnectorSyncRun,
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
from app.services.seed_math import (
    DATASET_SPECS,
    SEED_MONTHS,
    expected_kpis_for_month_index,
    month_end,
)

# Stable demo IDs for docs/tests
ORG_ID = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
OTHER_ORG_ID = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ADMIN_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
ANALYST_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")
VIEWER_ID = uuid.UUID("33333333-3333-4333-8333-333333333333")
OTHER_ADMIN_ID = uuid.UUID("44444444-4444-4444-8444-444444444444")


def _clear_org(db, org_id: uuid.UUID) -> None:
    # Children first where FKs require it; CASCADE covers most, but be explicit for re-seed.
    # Connector tables cleared so demo reset restores seed/CSV-only state.
    for model in (
        AuditEvent,
        ConnectorSyncRun,
        ConnectorCredential,
        ConnectorConnection,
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
    months = list(SEED_MONTHS)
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

        dataset_specs = DATASET_SPECS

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

        # Deterministic monthly snapshots from shared seed_math expectations
        for i, period in enumerate(months):
            period_end = month_end(period)
            values = expected_kpis_for_month_index(i)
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
            description="Default demo dashboard with KPIs, trend, breakdown, and funnel.",
            default_date_range_days=365,
            layout={"columns": 2, "chart_row": True},
            is_default=True,
        )
        db.add(dashboard)
        db.flush()
        pos = 0
        for code in [
            "revenue",
            "expenses",
            "gross_margin",
            "receivables",
            "inventory_value",
            "service_completion_rate",
        ]:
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
            pos += 1
        db.add(
            DashboardWidget(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                dashboard_id=dashboard.id,
                metric_definition_id=metrics_by_code["revenue"].id,
                title="Revenue trend",
                widget_type="trend",
                config={"metric_code": "revenue"},
                position=pos,
                is_visible=True,
            )
        )
        pos += 1
        db.add(
            DashboardWidget(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                dashboard_id=dashboard.id,
                metric_definition_id=metrics_by_code["revenue"].id,
                title="Revenue by channel",
                widget_type="breakdown",
                config={"metric_code": "revenue", "limit": 10},
                position=pos,
                is_visible=True,
            )
        )
        pos += 1
        db.add(
            DashboardWidget(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                dashboard_id=dashboard.id,
                metric_definition_id=metrics_by_code["expenses"].id,
                title="Expenses by category",
                widget_type="breakdown",
                config={"metric_code": "expenses", "limit": 10},
                position=pos,
                is_visible=True,
            )
        )
        pos += 1
        db.add(
            DashboardWidget(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                dashboard_id=dashboard.id,
                metric_definition_id=metrics_by_code["service_completion_rate"].id,
                title="Service funnel",
                widget_type="funnel",
                config={},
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
            AlertRule(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                name="Low service completion",
                metric_definition_id=metrics_by_code["service_completion_rate"].id,
                condition="below",
                threshold=Decimal("0.8500"),
                is_active=True,
                config={"notify": "in_app"},
            )
        )
        db.add(
            AlertRule(
                id=uuid.uuid4(),
                organization_id=ORG_ID,
                name="Revenue floor (inactive demo)",
                metric_definition_id=metrics_by_code["revenue"].id,
                condition="below",
                threshold=Decimal("100000.0000"),
                is_active=False,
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
