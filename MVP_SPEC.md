# Business Insights — MVP Specification

Product spec derived from portfolio `REQUIREMENTS.md` (Product 5). Features marked **Coming Soon** or listed under Backlog are not implemented yet.

## Purpose

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations without enterprise BI complexity. Initial MVP uses a **seeded demo dataset** and CSV import. Later optional connectors may read other portfolio products via documented APIs—**no cross-repository coupling** in MVP 1.

## Roles

| Role | Capabilities |
|------|----------------|
| Admin | Organization settings, users, all datasets/metrics/reports/alerts, demo reset |
| Analyst | Datasets, imports, metric definitions, dashboards, saved reports, AI ask/summary |
| Viewer | Read dashboards, KPIs, reports; no import/mutate |

Demo seed includes Admin, Analyst, and Viewer plus a second org for tenant tests.

## Entities

| Entity | Notes |
|--------|--------|
| Organization | Tenant root; all records organization-scoped |
| User | Demo login users with roles |
| Dataset | Named collection of imported/seeded rows |
| DatasetRow | Monthly fact rows (seed / CSV imports) |
| DataSource | Source metadata (CSV, seed, future connector) |
| ImportJob | Upload/import run status and summary |
| ImportMapping | Column mapping for CSV imports |
| MetricDefinition | Formula, source fields, refresh time, caveats |
| Dashboard | Layout of widgets; date range defaults |
| DashboardWidget | KPI/chart/table widget config |
| SavedReport | Named filters + metric selection |
| AlertRule | Threshold/anomaly rule (in-app; no paid push) |
| MetricSnapshot | Point-in-time computed metric values |
| AuditEvent | Approvals/important actions audit trail |
| ConnectorConnection | Org-scoped sibling product link (M6) |
| ConnectorCredential | Encrypted sibling token (never in API) |
| ConnectorSyncRun | Sync audit + partial flags |

## API groups (`/api/v1`)

| Group | Intent | M2 |
|-------|--------|----|
| `/auth` | Demo login + `/me` | Live |
| `/datasets` | List/get/patch, rows, CSV export | Live |
| `/imports` | Upload, mapping, preview/validate, commit + invalid-row summary | Live |
| `/metrics` | Compute KPIs by date range, drill, CSV export | Live |
| `/metric-definitions` | KPI definitions (formula, sources, caveats) | Live |
| `/dashboards` | Default + list with live KPI widgets | Live |
| `/widgets` | List + patch visibility/position | Live (M4) |
| `/reports` | List + metrics CSV export | Partial |
| `/alerts` | Alert rules + in-app evaluate | Live (M4) |
| `/demo/reset` | Admin re-seed (clears connectors) | Live (M4/M6) |
| `/connectors` | Optional sibling connect/health/sync | Live (M6, flag) |
| `/ai/ask-metrics` | NL question over allowlisted metric tools | Live (M3) |
| `/ai/weekly-summary` | Period comparison summary | Live (M3) |
| `/ai/metric-story` | **Metric Story** differentiator | Live (M3) |
| `/metrics/{code}/trend` | Monthly trend series | Live (M4) |
| `/metrics/{code}/breakdown` | Dimension breakdown | Live (M4) |
| `/metrics/charts/funnel` | Service funnel | Live (M4) |

Mobile (M5) reuses the same `/ai/ask-metrics`, `/metrics/{code}/breakdown`, and `/metrics/{code}/drill` endpoints — no new routes.

Shared conventions: UUID PKs, UTC timestamps, error shape `{error:{code,message,details}}`, pagination/search/sort on lists, organization authorization on every business endpoint. Mutations require admin or analyst.

AI baseline: request `{input, context_ids, options}` → response `{result, explanation, sources, requires_confirmation}`.

## Differentiator — Metric Story

**Metric Story** is a traceable narrative of:

1. What changed (metric + date range),
2. Which dimensions may explain the change,
3. What to investigate next.

Rules:

- Every claim links to a metric and date range (and preferably source rows).
- Separate facts from hypotheses.
- State insufficient data when applicable.
- No fabricated figures.
- AI cannot mutate business/financial records.
- Calculations remain deterministic backend code; AI explains retrieved metrics only.

## Acceptance criteria (target MVP)

- [x] CSV mapping/preview reports invalid rows before import.
- [x] Backend KPI calculations match seeded expected values.
- [x] Each KPI shows formula, source fields, and date range.
- [x] AI answers use retrieved metrics and period; insufficient data is stated.
- [x] Mobile offline cache of latest dashboard is read-only and shows last-updated time.
- [x] Demo login works against the same backend (web + Android API client).
- [x] No paid API required; DemoAIProvider default + optional Ollama adapter.
- [x] Unimplemented UI is marked Coming Soon and disabled.
- [x] Charts (trend, breakdown, funnel) on web without paid BI SaaS.
- [x] Dashboard layout customization (reorder/hide).
- [x] In-app threshold alerts (no paid push).
- [x] Demo reset endpoint/script.
- [x] Android NL ask-metrics cites retrieved metric + period; insufficient data stated.
- [x] From a successful Ask answer, open dimension breakdown for that metric+period.
- [x] From breakdown or KPI card, drill to underlying rows.
- [x] Offline Ask/drill require live API with a clear error (no invented metrics).

## Seed targets (Milestone 1 — done)

- [x] 12 months of fictional time-series data
- [x] 5 datasets
- [x] 6 metric definitions
- [x] Demo organization + ≥2 roles
- [x] Documented demo credentials

## Milestone backlog

### Milestone 2 — Core data & CRUD (done)

1. [x] Datasets list/detail/rows + CSV export
2. [x] CSV import wizard backend + web (upload, mapping, preview, validation, summary)
3. [x] Deterministic KPI calculation engine + unit tests vs seed expectations
4. [x] Metric definitions exposed (formula/source/caveats) via API + web
5. [x] Executive dashboard with date range + KPI cards
6. [x] Basic drill from KPI to underlying rows
7. [x] Org-scoped auth on mutations (viewer read-only)
8. [x] README demo steps

### Milestone 3 — AI differentiator (done)

1. [x] `AIProvider` + `DemoAIProvider` + optional Ollama adapter
2. [x] Allowlisted metric tools (`get_metric`, `compare_periods`, `dimension_breakdown`)
3. [x] Ask-metrics: NL → retrieved metric + date range; facts vs hypotheses; insufficient data
4. [x] Weekly/period summary with comparisons
5. [x] **Metric Story** with claim links; no fabricated figures; read-only
6. [x] Insights web UI (ask / weekly / story)
7. [x] Tests: retrieved metrics, insufficient-data, auth, no mutation

Deferred to M4 from earlier M3 notes: charts polish, dashboard layout customization.

### Milestone 4 — Polish (done)

8. [x] Charts (trend, category breakdown, service funnel) on web — free SVG/CSS
9. [x] Dashboard layout customization (reorder/hide)
10. [ ] Saved reports / saved filters UX (still minimal; CSV export live)
11. [x] Alert rules and in-app threshold alerts (no paid push)
12. [x] Mobile: date range, share sheet, offline cache (+ last updated); NL question still thin
13. [x] Demo reset endpoint/UI + `scripts.demo_reset`
14. [x] Optional connectors to other portfolio products (M6)
15. [ ] iOS native UI (KMP shared models ready)
16. [x] Expanded pytest + web typecheck/lint scripts

### Milestone 5 — Mobile NL Ask + drill (done)

1. [x] Android `InsightsApiClient.askMetrics` / `fetchBreakdown` / `fetchDrill` against existing APIs
2. [x] Ask Compose screen: NL question → verified metric + `date_range` + facts/hypotheses
3. [x] Breakdown screen driven by Ask response period; drill to source rows
4. [x] KPI card tap → drill using home date range
5. [x] Offline token: clear errors for Ask / breakdown / drill; KPI cache unchanged
6. [x] Docs (README / DEMO / MVP_SPEC) + health `0.5.0-m5`
7. [ ] Metric Story / weekly summary on mobile (deferred — web-only)
8. [ ] Mobile charts / alerts / iOS UI (deferred)

### Milestone 6 — Connectors + hardening (done)

1. [x] Models + migration: `ConnectorConnection`, `ConnectorCredential`, `ConnectorSyncRun`
2. [x] Consumer APIs: list/create/connect/disconnect/health/sync (+ sync-runs)
3. [x] Adapters for Inventory / CRM / Field / Invoice (`insights/v1` + path fallbacks)
4. [x] Sync into local connector datasets with provenance; KPI prefers verified local data
5. [x] Web Connectors UI + dashboard badges; `CONNECTORS_ENABLED` default false
6. [x] Demo reset clears connectors; credential encryption; audit connect/sync
7. [x] Pytest with mock HTTP; CI workflow; BACKUP.md; version `0.6.0-m6`

### Milestone 7 — Hardening (done)

1. [x] Fail-closed `CONNECTOR_CREDENTIALS_KEY` when connectors enabled (default/short rejected)
2. [x] KPI preference tests after mock sync + seed fallback when sync empty/failed
3. [x] Sibling contract smoke checklist (curl) in CONNECTORS.md
4. [x] CI: pytest connectors off/on, web typecheck+lint, mobile `assembleDebug`
5. [x] `/ready` DB readiness + connector vault check; structured sync logs (no secrets)
6. [x] Data ops: backup-before-enable, key rotation=reconnect, sync-run retention note
7. [x] Allowlist HTTPS preference (non-localhost); strict errors omit allowlist
8. [x] Version `0.7.0-m7` — no new metrics / no paid APIs / not GA

## Assumptions

- PostgreSQL via Docker Compose is the only infra dependency for local demo.
- Port defaults: Postgres `5437`, API `8005`, web `3005` (avoid clashes with sibling products).
- Milestone 2 does not require mobile offline run or paid services.
- Milestone 3 AI demos use `AI_PROVIDER=demo` by default; Ollama is optional and falls back to demo.
- Seed data is monthly; weekly summary compares equal-length periods (default latest vs prior month).
- Milestone 5 adds Android Ask + breakdown/drill only; no DB migration and no cross-product connectors.

