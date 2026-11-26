"""Pytest fixtures — in-memory SQLite for Milestone 1 smoke tests."""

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
from app.models import Base, DataSource, Dataset, Organization, User, UserRole

ORG_A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
ORG_B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ADMIN_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
ADMIN_B = uuid.UUID("44444444-4444-4444-8444-444444444444")
DATASET_A = uuid.UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
DATASET_B = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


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
                id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
                organization_id=ORG_A,
                email="analyst@insights.example.com",
                display_name="Alex Analyst",
                password_hash=pwd,
                role=UserRole.ANALYST.value,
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
    session.add_all(
        [
            Dataset(
                id=DATASET_A,
                organization_id=ORG_A,
                data_source_id=src_a.id,
                name="Sales Orders",
                description="Org A dataset",
                schema_fields=["revenue"],
                row_count=12,
            ),
            Dataset(
                id=DATASET_B,
                organization_id=ORG_B,
                data_source_id=src_b.id,
                name="Acme Private Sales",
                description="Org B dataset",
                schema_fields=["revenue"],
                row_count=1,
            ),
        ]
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
