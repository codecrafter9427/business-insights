# Business Insights — MVP Specification

Scaffold-aligned product spec derived from portfolio `REQUIREMENTS.md` (Product 5). Features marked **Coming Soon** or listed under Backlog are not implemented in the current skeleton.

## Purpose

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations without enterprise BI complexity. Initial MVP uses a **seeded demo dataset** and CSV import. Later optional connectors may read other portfolio products via documented APIs—**no cross-repository coupling** in MVP 1.

## Roles

| Role | Capabilities |
|------|----------------|
| Admin | Organization settings, users, all datasets/metrics/reports/alerts, demo reset |
| Analyst | Datasets, imports, metric definitions, dashboards, saved reports, AI ask/summary |
| Viewer | Read dashboards, KPIs, reports; no import/mutate |

Demo seed must include at least two roles and a demo organization.

## Entities

| Entity | Notes |
|--------|--------|
| Organization | Tenant root; all records organization-scoped |
| User | Demo login users with roles |
| Dataset | Named collection of imported/seeded rows |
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

## API groups (`/api/v1`)

| Group | Intent |
|-------|--------|
| `/datasets` | Dataset CRUD + list/search |
| `/imports` | CSV import jobs, mapping, preview (stub) |
| `/metrics` | Computed metric values / snapshots |
| `/metric-definitions` | KPI definitions (formula, sources, caveats) |
| `/dashboards` | Dashboard CRUD and layout |
| `/widgets` | Widget config under dashboards |
| `/reports` | Saved reports + CSV export stubs |
| `/alerts` | Alert rules and recent alerts |
| `/ai/ask-metrics` | NL question over allowlisted metric tools |
| `/ai/weekly-summary` | Period comparison summary |
| `/ai/metric-story` | **Metric Story** differentiator |

Shared conventions: UUID PKs, UTC timestamps, error shape `{error:{code,message,details}}`, pagination/search/sort on lists, organization authorization on every endpoint (to be enforced when auth is real).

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

- [ ] CSV mapping/preview reports invalid rows before import.
- [ ] Backend KPI calculations match seeded expected values.
- [ ] Each KPI shows formula, source fields, and date range.
- [ ] AI answers use retrieved metrics and period; insufficient data is stated.
- [ ] Mobile offline cache of latest dashboard is read-only and shows last-updated time.
- [ ] Demo login works on web and mobile against the same backend.
- [ ] No paid API required; Ollama or DemoAIProvider works for AI stubs.
- [ ] Unimplemented UI is marked Coming Soon and disabled (scaffold: done).

## Seed targets (Milestone 2+)

- 12 months of fictional time-series data
- 5 datasets
- 6 metric definitions
- Demo organization + ≥2 roles
- Documented demo credentials

## Backlog (explicitly out of scaffold)

1. Alembic models/migrations and realistic seed script
2. Secure demo auth + tenant authorization middleware
3. CSV import wizard (upload, mapping, preview, validation, summary)
4. Deterministic KPI calculation engine + unit tests
5. Charts (trend, category, top products/customers, funnel)
6. Drill from KPI/chart to underlying rows
7. Dashboard layout customization (reorder/hide)
8. Saved reports / saved filters + CSV export
9. Alert rules and in-app threshold/anomaly alerts
10. Real AI ask-metrics / weekly-summary / Metric Story with allowlisted tools
11. Mobile: date range, saved reports, NL question, share sheet, offline cache
12. Demo reset endpoint/UI
13. Optional future connectors to other portfolio products
14. iOS native UI (KMP shared already planned)
15. API/E2E tests, lint/format/type CI gates

## Assumptions

- Scaffold only for Agent E sprint zero; vertical slice follows after approval.
- PostgreSQL via Docker Compose is the only infra dependency for local demo.
- Port defaults: Postgres `5436`, API `8005`, web `3005` (avoid clashes with sibling products).
