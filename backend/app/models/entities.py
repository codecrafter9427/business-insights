"""SQLAlchemy entities for Business Insights Milestone 1."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.models.base import (
    Base,
    OrganizationScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class UserRole(StrEnum):
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class DataSourceKind(StrEnum):
    SEED = "seed"
    CSV = "csv"
    CONNECTOR = "connector"


class ImportJobStatus(StrEnum):
    PENDING = "pending"
    VALIDATING = "validating"
    IMPORTING = "importing"
    COMPLETED = "completed"
    FAILED = "failed"


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[list[User]] = relationship(back_populates="organization")
    datasets: Mapped[list[Dataset]] = relationship(back_populates="organization")


class User(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("organization_id", "email", name="uq_users_org_email"),)

    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default=UserRole.VIEWER.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="users")


class DataSource(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "data_sources"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default=DataSourceKind.SEED.value)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    datasets: Mapped[list[Dataset]] = relationship(back_populates="data_source")


class Dataset(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "datasets"

    data_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    schema_fields: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="datasets")
    data_source: Mapped[DataSource] = relationship(back_populates="datasets")
    rows: Mapped[list[DatasetRow]] = relationship(back_populates="dataset")
    import_jobs: Mapped[list[ImportJob]] = relationship(back_populates="dataset")


class DatasetRow(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    """Seeded / imported fact rows (12 months time-series support)."""

    __tablename__ = "dataset_rows"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "period_date",
            "dimension_key",
            name="uq_dataset_rows_period_dim",
        ),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    dimension_key: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    dimensions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    measures: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    dataset: Mapped[Dataset] = relationship(back_populates="rows")


class ImportJob(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "import_jobs"

    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ImportJobStatus.PENDING.value
    )
    source_filename: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    dataset: Mapped[Optional[Dataset]] = relationship(back_populates="import_jobs")
    mapping: Mapped[Optional[ImportMapping]] = relationship(
        back_populates="import_job", uselist=False
    )


class ImportMapping(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "import_mappings"

    import_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("import_jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    column_map: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    preview_rows: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)

    import_job: Mapped[ImportJob] = relationship(back_populates="mapping")


class MetricDefinition(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "metric_definitions"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_metric_definitions_org_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    source_fields: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="currency")
    caveats: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    refresh_cadence: Mapped[str] = mapped_column(String(64), nullable=False, default="monthly")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    snapshots: Mapped[list[MetricSnapshot]] = relationship(back_populates="metric_definition")


class Dashboard(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "dashboards"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_date_range_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    layout: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    widgets: Mapped[list[DashboardWidget]] = relationship(back_populates="dashboard")


class DashboardWidget(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "dashboard_widgets"

    dashboard_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dashboards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_definition_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("metric_definitions.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    widget_type: Mapped[str] = mapped_column(String(64), nullable=False, default="kpi")
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    dashboard: Mapped[Dashboard] = relationship(back_populates="widgets")


class SavedReport(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "saved_reports"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metric_codes: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class AlertRule(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "alert_rules"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    metric_definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("metric_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    condition: Mapped[str] = mapped_column(String(32), nullable=False, default="above")
    threshold: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class MetricSnapshot(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    __tablename__ = "metric_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "metric_definition_id",
            "period_start",
            "period_end",
            name="uq_metric_snapshots_period",
        ),
    )

    metric_definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("metric_definitions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    dimensions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    metric_definition: Mapped[MetricDefinition] = relationship(back_populates="snapshots")


class AuditEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audit_events"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ConnectorProductKey(StrEnum):
    INVENTORY_AI = "inventory_ai"
    SALES_CRM = "sales_crm"
    FIELD_SERVICE = "field_service"
    INVOICE_AI = "invoice_ai"


class ConnectorStatus(StrEnum):
    DISCONNECTED = "disconnected"
    CONNECTED = "connected"
    DEGRADED = "degraded"
    ERROR = "error"


class ConnectorSyncStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"


class ConnectorConnection(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    """Org-scoped link to a sibling portfolio product (HTTP only — no shared DB)."""

    __tablename__ = "connector_connections"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "product_key",
            name="uq_connector_connections_org_product",
        ),
    )

    product_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ConnectorStatus.DISCONNECTED.value
    )
    api_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    external_organization_hint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    last_health_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capabilities: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    credential: Mapped[Optional["ConnectorCredential"]] = relationship(
        back_populates="connection",
        uselist=False,
        cascade="all, delete-orphan",
    )
    sync_runs: Mapped[list["ConnectorSyncRun"]] = relationship(
        back_populates="connection",
        cascade="all, delete-orphan",
    )


class ConnectorCredential(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    """Encrypted sibling API token — never returned in API responses."""

    __tablename__ = "connector_credentials"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("connector_connections.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    key_id: Mapped[str] = mapped_column(String(64), nullable=False, default="v1")
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    token_hint: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    connection: Mapped[ConnectorConnection] = relationship(back_populates="credential")


class ConnectorSyncRun(UUIDPrimaryKeyMixin, TimestampMixin, OrganizationScopedMixin, Base):
    """Audit trail for a connector pull into local datasets."""

    __tablename__ = "connector_sync_runs"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("connector_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ConnectorSyncStatus.PENDING.value
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rows_written: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    http_statuses: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    missing_codes: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    connection: Mapped[ConnectorConnection] = relationship(back_populates="sync_runs")
