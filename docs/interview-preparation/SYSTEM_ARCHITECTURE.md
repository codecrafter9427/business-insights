# System Architecture — Business Insights

Code-grounded view of how web, API, DB, AI, mobile, and optional sibling connectors fit together.

## High-level layers

```mermaid
flowchart TB
  subgraph clients [Clients]
    WEB[Next.js web :3005]
    AND[Android KMP app]
  end

  subgraph api [FastAPI :8005]
    AUTH[/api/v1/auth]
    MET[/api/v1/metrics]
    AI[/api/v1/ai]
    CONN[/api/v1/connectors]
    OTHER[datasets imports dashboards alerts reports demo]
  end

  subgraph core [Compute and policy]
    KPI[kpi_engine.py]
    TOOLS[metric_tools.py]
    AIPROV[AIProvider Demo / Ollama]
    VAULT[credential_vault Fernet]
    SYNC[connectors/sync.py]
  end

  PG[(PostgreSQL :5437)]

  subgraph siblings [Optional sibling APIs]
    INV[Inventory :8000]
    CRM[Sales CRM :8002]
    FIELD[Field :8003]
    INVAI[Invoice :8004]
  end

  WEB --> api
  AND --> api
  AUTH --> PG
  MET --> KPI
  KPI --> PG
  AI --> TOOLS
  TOOLS --> KPI
  AI --> AIPROV
  CONN --> VAULT
  CONN --> SYNC
  SYNC --> siblings
  SYNC --> PG
  OTHER --> PG
```

## Request flow — KPI compute

```mermaid
sequenceDiagram
  participant C as Client
  participant M as metrics API
  participant K as kpi_engine
  participant DB as PostgreSQL

  C->>M: GET /api/v1/metrics?start&end
  M->>K: compute_all_kpis(org, start, end)
  loop each allowlisted code
    K->>K: resolve_dataset_name (seed vs Connector ·)
    K->>DB: load DatasetRow in range
    alt connector empty
      K->>DB: fallback seed/CSV dataset
    end
    K->>K: compute_metric_value(mode)
  end
  K-->>M: MetricResult list
  M-->>C: items with formula sources caveats
```

## Request flow — Ask metrics (AI)

```mermaid
sequenceDiagram
  participant C as Client
  participant A as ai.py
  participant T as metric_tools
  participant K as kpi_engine
  participant P as AIProvider

  C->>A: POST /api/v1/ai/ask-metrics
  A->>T: build_ask_tool_bundle(question)
  T->>T: detect_metric_code / period
  alt no match or zero rows
    T-->>A: insufficient_data bundle
  else matched
    T->>K: get_metric via compute_kpi
    K-->>T: MetricFact
    T-->>A: facts bundle
  end
  A->>P: ask_metrics(request + _tool_bundle)
  Note over P: Narrates facts only; never invents numbers
  P-->>C: AIResponseStub
```

## Request flow — Connector sync

```mermaid
sequenceDiagram
  participant Admin as Admin/Analyst
  participant API as connectors API
  participant V as Fernet vault
  participant HTTP as connectors/client
  participant Sib as Sibling :800x
  participant S as sync.py
  participant DB as PostgreSQL

  Admin->>API: POST /connectors/{id}/sync
  API->>V: decrypt_secret(ciphertext)
  S->>HTTP: probe_health + fetch_summary
  HTTP->>Sib: GET .../insights/v1/...
  Sib-->>HTTP: JSON summary
  HTTP-->>S: body + attempts
  S->>S: normalize_summary (map keys only)
  S->>DB: upsert Connector · datasets + provenance dims
  S->>DB: ConnectorSyncRun audit
  Note over S,DB: KPI later prefers synced rows when flag on; else seed
```

## Organization isolation

- Almost all business tables use `OrganizationScopedMixin` (`backend/app/models/base.py` + `entities.py`).
- `require_same_org` + 404-on-other-org pattern in deps/API (`backend/app/core/deps.py`).
- Seed includes second org **Acme Analytics Sandbox** for tenant tests (`test_auth_tenant.py`).

## Auth model (demo)

| Piece | Implementation |
|-------|----------------|
| Login | `POST /api/v1/auth/demo-login` |
| Password | PBKDF2-HMAC-SHA256 (`security.hash_password`) |
| Token | HMAC-SHA256 signed payload, 12h TTL |
| Roles | `admin` / `analyst` / `viewer` via `RequireMutator` |

Prototype only — documented as not production security.

## Health vs readiness

| Endpoint | Meaning |
|----------|---------|
| `GET /health` | Liveness; returns version `0.7.0-m7` |
| `GET /ready` | DB `SELECT 1`; if connectors on, vault key must pass fail-closed checks (503 otherwise) |

## Mobile vs web surface

| Capability | Web | Android |
|------------|-----|---------|
| KPI dashboard | Yes | Yes |
| Ask metrics | Yes | Yes |
| Weekly summary | Yes | No (deferred) |
| Metric Story | Yes | No (deferred) |
| Breakdown / drill | Yes | Yes (M5 focus) |
| Connectors UI | Yes (flag) | No |
| Alerts / layout | Yes | No |
| Offline KPI cache | N/A | SharedPreferences read-only |

## External dependency boundary

- **Required for demo:** Docker Postgres + local API (+ optional web/mobile).
- **Not required:** Ollama, paid LLMs, BI SaaS, sibling products.
- **Optional:** Sibling APIs behind allowlist; tokens encrypted at rest with `CONNECTOR_CREDENTIALS_KEY`.
