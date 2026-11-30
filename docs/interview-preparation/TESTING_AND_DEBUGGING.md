# Testing and Debugging — Business Insights

## Backend pytest

```bash
cd products/business-insights/backend
# activate .venv
pytest -q
```

Uses SQLite/test fixtures via `tests/conftest.py` (session/client helpers). Requirements include `pytest` (`backend/requirements.txt`).

### Test modules

| File | Focus |
|------|-------|
| `test_health.py` | `/health` version; `/ready` DB ok / 503 DB down / weak vault with connectors on |
| `test_auth_tenant.py` | Demo login roles; org isolation on datasets |
| `test_kpi_engine.py` | Pure math vs `seed_math` expectations; API + dashboard KPIs |
| `test_imports.py` | Import wizard invalid rows; drill; CSV export; viewer limits |
| `test_ai.py` | Ask/weekly/story; insufficient data; no mutation |
| `test_m4_polish.py` | Trend/breakdown/funnel; layout; alerts; demo reset admin-only |
| `test_connectors.py` | Flag off; connect/sync mocks; allowlist HTTPS; vault fail-closed; KPI prefer sync / seed fallback; secrets omitted |

### Provenance tests worth citing

- `test_kpi_prefers_synced_connector_rows`
- `test_kpi_falls_back_to_seed_when_sync_failed`
- `test_kpi_falls_back_to_seed_when_connector_dataset_empty`
- `test_ask_metrics_insufficient_data_unknown_metric`
- `test_ai_does_not_mutate_datasets`

## CI (`.github/workflows/ci.yml`)

Four jobs:

1. **backend-connectors-off** — `CONNECTORS_ENABLED=false`, pytest
2. **backend-connectors-on** — connectors true + strong vault key, pytest
3. **web** — Node 20, `tsc --noEmit`, `npm run lint`
4. **mobile** — JDK 17, `./gradlew :androidApp:assembleDebug`

Path resolution supports product-as-root or `products/business-insights/` monorepo layout.

## Web quality gates

```bash
cd web
npm run typecheck
npm run lint
```

## Mobile gates

```bash
cd mobile
./gradlew :androidApp:assembleDebug
# Windows: gradlew.bat :androidApp:assembleDebug
```

No instrumented Ask UI tests in-repo as of M7; behaviour verified manually per `DEMO.md`.

## Local debug checklist

| Symptom | Check |
|---------|-------|
| API won’t start with connectors | Vault key length/placeholder (`credential_vault`) |
| `/ready` 503 | DB down or vault error when connectors on |
| KPI = 0 unexpectedly | Date range outside seed; wrong org; empty connector preferred without fallback rows |
| Ask “EBITDA” | Expected insufficient_data |
| Emulator can’t reach API | Use `10.0.2.2:8005`; host firewall; API bound |
| Offline Ask fails | Intended — need live token |
| Sync failed | Sibling down; path mismatch; allowlist; token; see `ConnectorSyncRun.http_statuses` |
| Decrypt failed after key change | Reconnect siblings (documented rotation) |

## Logging

Connector sync: logger `business_insights.connectors` — outcome, product, ids, rows, missing codes; **no tokens/ciphertext**.

## Demo reset as debug tool

```bash
python -m scripts.demo_reset
# or POST /api/v1/demo/reset as admin
```

Clears connectors + re-seeds fictional baseline.

## Manual sibling smoke

Curl checklist in root `CONNECTORS.md` (Inventory/CRM/Field/Invoice health + summary paths).
