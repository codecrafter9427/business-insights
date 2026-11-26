"""Pytest fixtures — in-memory SQLite for Milestone 2 tests."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.core.security import hash_password
from app.main import app
from decimal import Decimal

from app.models import (
    AlertRule,
    Base,
    Dashboard,
    DashboardWidget,
    DataSource,
    Dataset,
    DatasetRow,
    MetricDefinition,
    Organization,
    User,
    UserRole,
)
from app.services.seed_math import DATASET_SPECS, SEED_MONTHS

ORG_A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
ORG_B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ADMIN_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
ANALYST_A = uuid.UUID("22222222-2222-4222-8222-222222222222")
VIEWER_A = uuid.UUID("33333333-3333-4333-8333-333333333333")
ADMIN_B = uuid.UUID("44444444-4444-4444-8444-444444444444")
DATASET_A = uuid.UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
DATASET_B = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


METRIC_DEFS = [
    {
        "code": "revenue",
        "name": "Revenue",
        "formula": "SUM(sales_orders.revenue)",
        "source_fields": ["sales_orders.revenue"],
        "unit": "currency",
        "caveats": "Demo seed only.",
    },
    {
        "code": "expenses",
        "name": "Operating Expenses",
        "formula": "SUM(operating_expenses.amount)",
        "source_fields": ["operating_expenses.amount"],
        "unit": "currency",
        "caveats": "Excludes capital purchases.",
    },
    {
        "code": "gross_margin",
        "name": "Gross Margin",
        "formula": "(SUM(revenue) - SUM(cogs)) / SUM(revenue)",
        "source_fields": ["sales_orders.revenue", "sales_orders.cogs"],
        "unit": "ratio",
        "caveats": "Requires cost data.",
    },
    {
        "code": "receivables",
        "name": "Accounts Receivable",
        "formula": "LAST(invoices.receivables)",
        "source_fields": ["invoices_ar_ap.receivables"],
        "unit": "currency",
        "caveats": "Point-in-time balance.",
    },
    {
        "code": "inventory_value",
        "name": "Inventory Value",
        "formula": "SUM(inventory_valuation.on_hand_value)",
        "source_fields": ["inventory_valuation.on_hand_value"],
        "unit": "currency",
        "caveats": "Seeded valuation.",
    },
    {
        "code": "service_completion_rate",
        "name": "Service Completion Rate",
        "formula": "SUM(completed) / SUM(opened)",
        "source_fields": ["service_jobs.completed", "service_jobs.opened"],
        "unit": "ratio",
        "caveats": "Cancelled excluded from denominator.",
    },
]


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, _connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Session:
    SessionLocal = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = SessionLocal()

    org_a = Organization(id=ORG_A, name="Northwind Insights Demo", slug="northwind-insights")
    org_b = Organization(id=ORG_B, name="Acme Analytics Sandbox", slug="acme-sandbox")
    session.add_all([org_a, org_b])
    session.flush()

    pwd = hash_password("demo")
    session.add_all(
        [
            User(
                id=ADMIN_A,
                organization_id=ORG_A,
                email="demo@insights.example.com",
                display_name="Dana Admin",
                password_hash=pwd,
                role=UserRole.ADMIN.value,
            ),
            User(
                id=ANALYST_A,
                organization_id=ORG_A,
                email="analyst@insights.example.com",
                display_name="Alex Analyst",
                password_hash=pwd,
                role=UserRole.ANALYST.value,
            ),
            User(
                id=VIEWER_A,
                organization_id=ORG_A,
                email="viewer@insights.example.com",
                display_name="Vera Viewer",
                password_hash=pwd,
                role=UserRole.VIEWER.value,
            ),
            User(
                id=ADMIN_B,
                organization_id=ORG_B,
                email="admin@acme-sandbox.example.com",
                display_name="Casey Contoso",
                password_hash=pwd,
                role=UserRole.ADMIN.value,
            ),
        ]
    )
    session.flush()

    src_a = DataSource(
        id=uuid.uuid4(),
        organization_id=ORG_A,
        name="Seed A",
        kind="seed",
        config={},
    )
    src_b = DataSource(
        id=uuid.uuid4(),
        organization_id=ORG_B,
        name="Seed B",
        kind="seed",
        config={},
    )
    session.add_all([src_a, src_b])
    session.flush()

    # Full seed datasets for Org A (KPI engine tests)
    datasets_by_name: dict[str, Dataset] = {}
    for idx, spec in enumerate(DATASET_SPECS):
        ds_id = DATASET_A if idx == 0 else uuid.uuid4()
        ds = Dataset(
            id=ds_id,
            organization_id=ORG_A,
            data_source_id=src_a.id,
            name=spec["name"],
            description=spec["description"],
            schema_fields=spec["schema_fields"],
            row_count=0,
        )
        session.add(ds)
        session.flush()
        row_count = 0
        for i, period in enumerate(SEED_MONTHS):
            for ch in spec["channels"]:
                session.add(
                    DatasetRow(
                        id=uuid.uuid4(),
                        organization_id=ORG_A,
                        dataset_id=ds.id,
                        period_date=period,
                        dimension_key=ch,
                        dimensions={"segment": ch},
                        measures=spec["builder"](i, ch),
                    )
                )
                row_count += 1
        ds.row_count = row_count
        datasets_by_name[spec["name"]] = ds

    # Org B private dataset
    session.add(
        Dataset(
            id=DATASET_B,
            organization_id=ORG_B,
            data_source_id=src_b.id,
            name="Acme Private Sales",
            description="Org B dataset",
            schema_fields=["revenue"],
            row_count=1,
        )
    )

    metrics_by_code: dict[str, MetricDefinition] = {}
    for md in METRIC_DEFS:
        m = MetricDefinition(
            id=uuid.uuid4(),
            organization_id=ORG_A,
            code=md["code"],
            name=md["name"],
            description=md["name"],
            formula=md["formula"],
            source_fields=md["source_fields"],
            unit=md["unit"],
            caveats=md["caveats"],
            refresh_cadence="monthly",
            is_active=True,
        )
        session.add(m)
        metrics_by_code[md["code"]] = m
    session.flush()

    dashboard = Dashboard(
        id=uuid.uuid4(),
        organization_id=ORG_A,
        name="Executive Overview",
        description="Default demo dashboard",
        default_date_range_days=365,
        layout={"columns": 2, "chart_row": True},
        is_default=True,
    )
    session.add(dashboard)
    session.flush()
    pos = 0
    for code in METRIC_DEFS:
        session.add(
            DashboardWidget(
                id=uuid.uuid4(),
                organization_id=ORG_A,
                dashboard_id=dashboard.id,
                metric_definition_id=metrics_by_code[code["code"]].id,
                title=code["name"],
                widget_type="kpi",
                config={"metric_code": code["code"]},
                position=pos,
                is_visible=True,
            )
        )
        pos += 1
    session.add(
        DashboardWidget(
            id=uuid.uuid4(),
            organization_id=ORG_A,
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
    session.add(
        DashboardWidget(
            id=uuid.uuid4(),
            organization_id=ORG_A,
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
    session.add(
        DashboardWidget(
            id=uuid.uuid4(),
            organization_id=ORG_A,
            dashboard_id=dashboard.id,
            metric_definition_id=metrics_by_code["service_completion_rate"].id,
            title="Service funnel",
            widget_type="funnel",
            config={},
            position=pos,
            is_visible=True,
        )
    )

    session.add(
        AlertRule(
            id=uuid.uuid4(),
            organization_id=ORG_A,
            name="High expenses threshold",
            metric_definition_id=metrics_by_code["expenses"].id,
            condition="above",
            threshold=Decimal("45000.0000"),
            is_active=True,
            config={"notify": "in_app"},
        )
    )
    session.add(
        AlertRule(
            id=uuid.uuid4(),
            organization_id=ORG_A,
            name="Low service completion",
            metric_definition_id=metrics_by_code["service_completion_rate"].id,
            condition="below",
            threshold=Decimal("0.8500"),
            is_active=True,
            config={"notify": "in_app"},
        )
    )

    session.commit()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth_header(client: TestClient, email: str = "demo@insights.example.com") -> dict[str, str]:
    login = client.post(
        "/api/v1/auth/demo-login",
        json={"email": email, "password": "demo"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
