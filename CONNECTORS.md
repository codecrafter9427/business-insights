# Business Insights — Portfolio connectors (M6)

Optional **read-only** HTTP consumers of sibling products. No shared databases.
Default demos keep **seed + CSV + DemoAI** with `CONNECTORS_ENABLED=false`.

## Enable

```env
CONNECTORS_ENABLED=true
CONNECTOR_CREDENTIALS_KEY=replace-me-long-secret
CONNECTOR_BASE_URL_ALLOWLIST=http://localhost:8000,http://localhost:8001,http://localhost:8002,http://localhost:8003,http://localhost:8004
```

Sibling defaults: Inventory `8000` (also allowlist `8001`), Sales CRM `8002`, Field Service `8003`, Invoice AI `8004`. Insights API remains `8005`.

## Consumer API (`/api/v1/connectors`)

| Method | Path | Role |
|--------|------|------|
| GET | `/connectors` | any (returns `enabled` + catalog even when off) |
| POST | `/connectors` | admin |
| POST | `/connectors/{id}/connect` | admin (stores encrypted token; never returned) |
| POST | `/connectors/{id}/disconnect` | admin |
| POST | `/connectors/{id}/health` | admin/analyst |
| POST | `/connectors/{id}/sync` | admin/analyst |
| GET | `/connectors/{id}/sync-runs` | any |

## Producer contract (expected)

Base: `{sibling}/api/v1/connectors/insights/v1`

| Path | Notes |
|------|--------|
| `GET /health` | `{ status, product, api_version, organization_id?, generated_at? }` |
| `GET /summary` | Product summary metrics (preferred) |
| `GET /payables/summary` | **Invoice AI** (no `/summary`); maps `outstanding_balance`, nested `paid_this_month.amount_paid` |
| Other fallbacks | CRM: `pipeline-by-stage`; Invoice: `payables/aging`, `payables/supplier-spend` |

Auth (producer-side): Bearer service token (`INSIGHTS_CONNECTOR_TOKEN` / connector key) and optional `X-Organization-Id`. Insights stores the token encrypted with `CONNECTOR_CREDENTIALS_KEY` (Fernet).

### Metric mapping (consumer)

| Insights KPI | Producer | Summary keys accepted |
|--------------|----------|------------------------|
| `inventory_value` | Inventory AI | `inventory_value`, `stock_value`, `on_hand_value` |
| `revenue` | Sales CRM | `revenue`, `won_total`, `closed_revenue` |
| `service_completion_rate` | Field Service | `completion_rate` or `completed`/`opened` / `jobs_by_status` |
| `expenses` | Invoice AI | `paid_this_month`, `total_spend`, `supplier_spend` |
| `receivables` | Invoice AI | `outstanding`, `aging_totals`, `receivables` |
| `gross_margin` | — | Remains seed/CSV unless CRM exposes COGS |

Sync writes **local** datasets named `Connector · …` with provenance dimensions `source_product`, `last_synced_at`, `connection_id`. KPI/AI prefer those rows when connectors are enabled; otherwise seed/CSV. **No invented figures.**

## If producer paths differ

Adapters try documented paths in order and record attempts on the sync run. Missing codes → `partial` status; sibling down → `failed` / connection `error` or `degraded`; dashboard continues on seed/CSV.

## Demo reset

`POST /api/v1/demo/reset` (admin) clears connector connections, credentials, sync runs, and connector datasets, then re-seeds.
