# Backend Deep Dive — KPI Compute + Connector Sync

Primary paths: `backend/app/services/kpi_engine.py`, `metric_tools.py`, `services/connectors/*`, `credential_vault.py`, `api/v1/*`.

## API surface (routers)

Mounted in `backend/app/api/v1/__init__.py` under `/api/v1`:

| Prefix | Module |
|--------|--------|
| `/auth` | `auth.py` |
| `/datasets` | `datasets.py` |
| `/imports` | `imports.py` |
| `/metrics`, `/metric-definitions` | `metrics.py` |
| `/dashboards`, `/widgets` | `dashboards.py` |
| `/reports` | `reports.py` |
| `/alerts` | `alerts.py` |
| `/ai` | `ai.py` |
| `/connectors` | `connectors.py` |
| `/demo` | `demo.py` |

Error shape: `{error:{code,message,details}}` (`core/errors.py`). Mutations: admin/analyst (`RequireMutator`).

---

## Part A — Deterministic KPI engine

### Allowlist

`METRIC_SOURCES` maps each code → dataset name, aggregation **mode**, measure fields, drill fields. Unknown codes are rejected at compute time (`compute_kpi` returns `None`).

### Aggregation modes

| Mode | Behaviour |
|------|-----------|
| `sum` | Sum field across all in-range rows |
| `last_sum` | Sum field on rows of **max `period_date` only** (point-in-time balances) |
| `margin` | (sum revenue − sum cogs) / sum revenue; 0 if revenue 0 |
| `ratio` | sum num / sum den; 0 if den 0 |

Quantize: ratios to 4 dp; currency-like to 2 dp (`_quantize`).

### Dataset resolution + provenance

```text
seed_name = METRIC_SOURCES[code]["dataset"]
preferred = resolve_dataset_name(code, seed_name)
  → if connectors_enabled AND connector_prefer_synced:
       CONNECTOR_DATASET_FOR_METRIC[code]  # e.g. "Connector · Sales Orders"
    else seed_name
rows, used_name = load_dataset_rows_with_source(preferred, fallback=seed_name)
```

If preferred connector dataset has **no in-range rows**, engine falls back to seed/CSV. **Never invents values.**

When connector rows are used and carry `dimensions.source_product`, caveats append `Source: <product>; last_synced_at=...`.

### Related compute helpers

| Function | Use |
|----------|-----|
| `drill_rows` | Paginated underlying rows; last_sum filter applied |
| `metric_trend` | Per-period series for charts |
| `dimension_breakdown` | Top-N by `dimension_key` |
| `service_funnel` | Opened / completed / cancelled from Service Jobs |

### Seed expectations

`seed_math.py` builds deterministic monthly series and expected KPI values used by `test_kpi_engine.py`. Seed window: `SEED_MONTHS` ending Oct 2026 (12 months).

---

## Part B — Connector sync path (M6/M7)

### Feature flag + fail-closed vault

Settings (`core/config.py`):

- `CONNECTORS_ENABLED` default **false**
- `CONNECTOR_CREDENTIALS_KEY` — when connectors on: ≥24 chars, not placeholder (`credential_vault.validate_connector_credentials_key`)
- Startup lifespan in `main.py` calls `assert_connectors_vault_ready()` if enabled
- Encrypt path also asserts vault ready

Fernet key derivation: SHA-256 of secret → urlsafe base64 (`_fernet`). Ciphertext stored on `ConnectorCredential`; plaintext never returned in API (`token_hint` only).

### Allowlist / SSRF hygiene (`connectors/client.py`)

1. Base URL must be in `CONNECTOR_BASE_URL_ALLOWLIST`.
2. No credentials embedded in URL.
3. Non-localhost requires `https://` when `CONNECTOR_REQUIRE_HTTPS_NON_LOCALHOST=true`.
4. Timeouts; `follow_redirects=False`.
5. Strict errors omit allowlist contents from client responses.
6. Paths under `/api/v1/connectors/insights/v1/`.

### Product catalog (`registry.py`)

| `product_key` | Metrics | Default base | Summary paths (order) |
|---------------|---------|--------------|------------------------|
| `inventory_ai` | `inventory_value` | :8000 | `summary` |
| `sales_crm` | `revenue` | :8002 | `summary`, `pipeline-by-stage` |
| `field_service` | `service_completion_rate` | :8003 | `summary` |
| `invoice_ai` | `expenses`, `receivables` | :8004 | `payables/summary`, `summary`, aging, supplier-spend |

`gross_margin` has **no** connector dataset mapping — remains seed/CSV unless CRM later exposes COGS in a way that feeds sales rows (adapter may map `cogs` if present; margin still needs revenue+cogs rows).

### Sync algorithm (`sync.run_sync`)

1. Create `ConnectorSyncRun` status `running`.
2. Decrypt token; `probe_health`.
3. `fetch_summary` tries catalog paths; records HTTP attempts.
4. `normalize_summary(product_key, payload)` — **only maps keys present**; missing codes → `partial`.
5. `_upsert_connector_dataset`: replace rows for `Connector · …` datasets; stamp dimensions `source_product`, `last_synced_at`, `connection_id`.
6. Status: `succeeded` / `partial` / `failed`; connection status `connected` / `degraded` / `error`.
7. Structured log without secrets (`_log_sync_outcome`).

### Adapter principle (`adapters.py`)

Documented explicitly: **Never invent figures — only map keys present in the producer response.**  
Special cases: nested Invoice `paid_this_month.amount_paid`; Field rate-only → scale rate to completed/opened with `rate_scaled` dimension (ratio preserved from verified rate, not absolute invented job counts from thin air).

### KPI preference after sync

With connectors enabled + `connector_prefer_synced=true`, compute prefers connector dataset names; empty/failed sync → seed fallback (covered by `test_connectors.py` KPI preference tests).

### Demo reset

`POST /api/v1/demo/reset` (admin) clears connector connections/credentials/sync runs/connector datasets and re-seeds (`demo.py` / `scripts.demo_reset`).

---

## Part C — AI tool layer (brief; see AI_IMPLEMENTATION.md)

API builds `_tool_bundle` **before** provider call (`api/v1/ai.py`). Providers only explain the bundle. Allowlisted tools: `get_metric`, `compare_periods`, `dimension_breakdown`, `list_metrics` (`metric_tools.py`).

---

## Interview sound bites

1. “Numbers come from `compute_metric_value` on `DatasetRow` JSON measures — AI never writes those.”
2. “Connectors copy sibling summaries into **local** rows with provenance; dashboard still works on seed if sibling is down.”
3. “Vault is fail-closed: weak key with connectors on → boot/`/ready` refuse.”
