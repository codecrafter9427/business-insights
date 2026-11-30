# Database Design — Business Insights

Schema from SQLAlchemy models in `backend/app/models/entities.py` and Alembic revisions:

- `backend/alembic/versions/20261126_0001_initial_schema.py`
- `backend/alembic/versions/20261127_0002_connectors.py`

Conventions: UUID PKs, UTC timestamps (`TimestampMixin`), org scoping via `organization_id` FK.

## ER diagram (core + connectors)

```mermaid
erDiagram
  organizations ||--o{ users : has
  organizations ||--o{ datasets : owns
  organizations ||--o{ data_sources : owns
  organizations ||--o{ metric_definitions : owns
  organizations ||--o{ dashboards : owns
  organizations ||--o{ saved_reports : owns
  organizations ||--o{ alert_rules : owns
  organizations ||--o{ audit_events : logs
  organizations ||--o{ connector_connections : links

  data_sources ||--o{ datasets : feeds
  datasets ||--o{ dataset_rows : contains
  datasets ||--o{ import_jobs : imported_via
  import_jobs ||--o| import_mappings : has

  metric_definitions ||--o{ metric_snapshots : snapshots
  metric_definitions ||--o{ dashboard_widgets : shown_as
  metric_definitions ||--o{ alert_rules : watched_by

  dashboards ||--o{ dashboard_widgets : layout

  connector_connections ||--o| connector_credentials : stores
  connector_connections ||--o{ connector_sync_runs : audits

  organizations {
    uuid id PK
    string name
    string slug UK
    bool is_active
  }

  users {
    uuid id PK
    uuid organization_id FK
    string email
    string role
    string password_hash
  }

  data_sources {
    uuid id PK
    uuid organization_id FK
    string kind
    json config
  }

  datasets {
    uuid id PK
    uuid organization_id FK
    uuid data_source_id FK
    string name
    int row_count
    bool is_archived
  }

  dataset_rows {
    uuid id PK
    uuid organization_id FK
    uuid dataset_id FK
    date period_date
    string dimension_key
    json dimensions
    json measures
  }

  metric_definitions {
    uuid id PK
    uuid organization_id FK
    string code
    string formula
    json source_fields
    string caveats
  }

  dashboards {
    uuid id PK
    uuid organization_id FK
    json layout
    bool is_default
  }

  dashboard_widgets {
    uuid id PK
    uuid dashboard_id FK
    uuid metric_definition_id FK
    string widget_type
    int position
    bool is_visible
  }

  alert_rules {
    uuid id PK
    uuid metric_definition_id FK
    string condition
    numeric threshold
    bool is_active
  }

  connector_connections {
    uuid id PK
    uuid organization_id FK
    string product_key
    string base_url
    string status
  }

  connector_credentials {
    uuid id PK
    uuid connection_id FK
    string ciphertext
    string token_hint
  }

  connector_sync_runs {
    uuid id PK
    uuid connection_id FK
    string status
    int rows_written
    bool partial
    json missing_codes
    json http_statuses
  }
```

## Entity notes

### Fact storage model

`dataset_rows` is a flexible fact table:

- **Grain:** `(dataset_id, period_date, dimension_key)` unique.
- **dimensions** JSON: e.g. channel, warehouse; connector provenance (`source_product`, `last_synced_at`, `connection_id`).
- **measures** JSON: numeric fields consumed by `kpi_engine` (`revenue`, `amount`, `on_hand_value`, …).

This avoids a rigid star schema while keeping KPI logic typed in Python via `METRIC_SOURCES`.

### Data source kinds

`DataSourceKind`: `seed` | `csv` | `connector`. Connector sources store `config.connection_id` / `product_key`.

### Metric definitions vs snapshots

- `metric_definitions`: human-readable formula, source fields, caveats, cadence — **not** the live compute path.
- Live KPIs are computed on read from rows (`kpi_engine`).
- `metric_snapshots` exists for point-in-time storage (entity present); dashboard path uses live compute.

### Imports

`import_jobs` + `import_mappings`: upload → map columns → preview invalid rows → commit into `dataset_rows`.

### Alerts

`alert_rules` reference a metric definition; evaluate compares computed KPI to threshold (`above` / etc.) in-process — no push vendor table.

### Connectors (M6)

| Table | Purpose |
|-------|---------|
| `connector_connections` | Org + product_key unique; base_url; status |
| `connector_credentials` | Encrypted token; never in list API |
| `connector_sync_runs` | Audit HTTP attempts, partial/missing codes, rows_written |

Retention guidance: `CONNECTOR_SYNC_RUN_RETENTION_DAYS` (default 90) — **not** auto-pruned in M7 (`BACKUP.md` / `CONNECTORS.md`).

### Audit

`audit_events`: action, entity_type, details JSON (e.g. connect/sync). Not a full compliance system.

## Multi-tenancy

Every business query filters by `organization_id` from the auth principal. Cross-org access returns not-found-style errors in tests (`test_auth_tenant.py`).

## Migrations

Local: `alembic upgrade head` against Compose Postgres DB `business_insights` on port **5437**.
