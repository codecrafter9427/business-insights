# Business Insights — Portfolio connectors (M6/M7)

Optional **read-only** HTTP consumers of sibling products. No shared databases.
Default demos keep **seed + CSV + DemoAI** with `CONNECTORS_ENABLED=false`.

## Enable (M7 fail-closed vault)

```env
CONNECTORS_ENABLED=true
# Must be ≥24 chars and NOT a documented placeholder (startup + encrypt fail closed).
CONNECTOR_CREDENTIALS_KEY=your-unique-long-vault-secret-here
CONNECTOR_BASE_URL_ALLOWLIST=http://localhost:8000,http://localhost:8001,http://localhost:8002,http://localhost:8003,http://localhost:8004
CONNECTOR_STRICT_ERRORS=true
CONNECTOR_REQUIRE_HTTPS_NON_LOCALHOST=true
CONNECTOR_SYNC_RUN_RETENTION_DAYS=90
```

**Before enabling connectors on a non-throwaway DB:** take a Postgres backup (see [BACKUP.md](./BACKUP.md)).

Sibling defaults: Inventory `8000` (also allowlist `8001`), Sales CRM `8002`, Field Service `8003`, Invoice AI `8004`. Insights API remains `8005`.

### Key rotation

1. Set a new `CONNECTOR_CREDENTIALS_KEY` and restart the API (old ciphertext becomes unreadable).
2. Admin **Disconnect** then **Connect** each sibling with its service token (re-encrypt under the new key).
3. Re-run **Health** / **Sync**. There is no silent re-encrypt path — reconnect is the rotation procedure.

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

## Sibling contract smoke checklist (manual / curl)

Insights **consumes** only — siblings must expose the producer paths. No paid APIs. Replace `$TOKEN` with each product’s `INSIGHTS_CONNECTOR_TOKEN` (or minted connector key) and `$ORG` when required.

### Inventory AI (`http://localhost:8000`)

```bash
curl -s -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  http://localhost:8000/api/v1/connectors/insights/v1/health
curl -s -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  http://localhost:8000/api/v1/connectors/insights/v1/summary
```

Expect: `api_version` present; summary includes `inventory_value` / `stock_value` / `on_hand_value`.

### Sales CRM (`http://localhost:8002`)

```bash
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8002/api/v1/connectors/insights/v1/health
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8002/api/v1/connectors/insights/v1/summary
# Fallback if summary empty:
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8002/api/v1/connectors/insights/v1/pipeline-by-stage
```

Expect: revenue-related keys (`revenue`, `won_total`, or `closed_revenue`).

### Field Service (`http://localhost:8003`)

```bash
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8003/api/v1/connectors/insights/v1/health
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8003/api/v1/connectors/insights/v1/summary
```

Expect: `completion_rate` or `completed`/`opened` (or `jobs_by_status`).

### Invoice AI (`http://localhost:8004`)

```bash
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8004/api/v1/connectors/insights/v1/health
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8004/api/v1/connectors/insights/v1/payables/summary
# Fallbacks:
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8004/api/v1/connectors/insights/v1/payables/aging
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8004/api/v1/connectors/insights/v1/payables/supplier-spend
```

Expect: outstanding / paid_this_month (or aging / supplier-spend) — maps to `receivables` / `expenses`.

### Insights consumer (after siblings OK)

1. Backup DB → set strong `CONNECTOR_CREDENTIALS_KEY` → `CONNECTORS_ENABLED=true` → restart API `:8005`.
2. `GET http://localhost:8005/ready` → `database=ok`, `connector_vault=ok`.
3. Web **Connectors**: create → connect with sibling token → Health → Sync.
4. Dashboard KPI caveats may show `Source: <product_key>`; drill rows include provenance dimensions.

## If producer paths differ

Adapters try documented paths in order and record attempts on the sync run. Missing codes → `partial` status; sibling down → `failed` / connection `error` or `degraded`; dashboard continues on seed/CSV.

## Sync-run retention

`CONNECTOR_SYNC_RUN_RETENTION_DAYS` (default **90**) is guidance for operators. M7 does not auto-prune; drop older `connector_sync_runs` rows in maintenance windows if the table grows. Prefer backup before bulk deletes.

## Demo reset

`POST /api/v1/demo/reset` (admin) clears connector connections, credentials, sync runs, and connector datasets, then re-seeds.
