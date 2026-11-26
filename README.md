# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Milestone 3 complete (ask-metrics, weekly/period summary, Metric Story differentiator via DemoAIProvider + optional Ollama). Charts polish, layout customization, and mobile remain backlog (M4).

## Purpose

Portfolio MVP for executive dashboards, metric definitions, CSV-backed datasets, saved reports, alerts, and explainable AI summaries (“Metric Story”). The first MVP uses its **own seeded demo dataset** and CSV import. Optional connectors to other portfolio products are a later milestone—**no cross-product coupling** in this product.

## Stack

| Layer | Technology |
|-------|------------|
| Web | Next.js + TypeScript |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| API | REST JSON under `/api/v1` |
| Database | PostgreSQL (UUID PKs, UTC timestamps) |
| AI | `AIProvider` + deterministic `DemoAIProvider` (default); optional local Ollama adapter |
| Mobile | Kotlin Multiplatform shared logic + native Android UI (iOS UI follow-up) |

## Local setup

### Prerequisites

- Docker Desktop (PostgreSQL via Compose)
- Python 3.11+
- Node.js 20+
- Android Studio / JDK 17 (for mobile; optional)
- Optional: [Ollama](https://ollama.com) with a local open model (not required)

### 1. Environment

```bash
cd products/business-insights
cp .env.example .env
# Edit .env if needed; placeholders only—no secrets committed
```

### 2. Database

```bash
docker compose up -d
```

PostgreSQL listens on `localhost:5437` by default (see `.env.example`; avoids sibling product port clashes).

### 3. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8005
```

Health check: `GET http://localhost:8005/health`

### 4. Web

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3005`. Use demo credentials below against the running API.

### 5. Mobile (Android) — optional

```bash
cd mobile
# Open in Android Studio, or:
./gradlew :androidApp:assembleDebug
```

## Demo credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | `demo@insights.example.com` | `demo` |
| Analyst | `analyst@insights.example.com` | `demo` |
| Viewer | `viewer@insights.example.com` | `demo` |

All users belong to org **Northwind Insights Demo**. A second org (**Acme Analytics Sandbox**) is seeded only for tenant-isolation tests (`admin@acme-sandbox.example.com` / `demo`).

Auth is **demo login only**—HMAC bearer tokens + PBKDF2 password hashes. Not production security.

**Roles:** Admin/Analyst can import and mutate; Viewer is read-only (dashboard/datasets/metrics/AI ask).

## AI setup (works without Ollama)

Default configuration needs **no model download and no network**:

1. Keep `AI_PROVIDER=demo` in `.env` (this is the default in `.env.example`).
2. Start the API as usual. All `/api/v1/ai/*` endpoints use `DemoAIProvider`.
3. The provider narrates **only** figures returned by allowlisted metric tools (`get_metric`, `compare_periods`, `dimension_breakdown`). KPI math stays in `kpi_engine.py`.
4. Open **Insights** in the web app to try ask-metrics, weekly summary, and Metric Story.

Optional Ollama (local only):

```bash
# Install Ollama, pull an open model, then:
# AI_PROVIDER=ollama
# OLLAMA_BASE_URL=http://localhost:11434
# OLLAMA_MODEL=llama3.2
```

If Ollama is unreachable, the adapter falls back to `DemoAIProvider` automatically. **No paid LLM APIs.**

AI rules enforced in this product:

- Answers identify metric + date range used
- Facts are separated from hypotheses
- Insufficient data is stated when no rows / no allowlisted metric match
- AI endpoints are read-only (cannot mutate business/financial records)
- Every Metric Story claim links to metric + date range

## Milestone 3 demo steps

1. Start Postgres, migrate, seed, and run API on port **8005**; run web on **3005**.
2. Sign in as `demo@insights.example.com` / `demo`.
3. Open **Insights**.
4. **Ask metrics** — ask `What was our revenue last month?` Confirm the answer names revenue, shows Oct 2026 range, and cites a retrieved value. Try `What is our EBITDA?` and confirm **Insufficient data**.
5. **Weekly summary** — Run with defaults. Confirm period comparison (Oct 2026 vs Sep 2026) across KPIs with facts listed.
6. **Metric Story** — Select Revenue and Run. Confirm what changed, dimensional deltas (e.g. web/retail/partner), hypotheses labeled separately, investigate-next steps, and claim links on each fact.
7. Optionally re-check Dashboard / Imports from M2 still work.

## Milestone 2 demo steps (still valid)

1. **Dashboard** — date range Nov 2025–Oct 2026; six KPI cards with formula/sources/caveats; Drill + Export CSV.
2. **Datasets** / **Metrics** / **Imports** — as in M2 (CSV mapping reports invalid rows; viewer cannot import).

Sample CSV for import:

```csv
period,channel,revenue,units,cogs
2026-11-01,web,55000,400,22000
2026-11-01,retail,48000,350,19000
bad-date,web,100,1,50
```

## Seed contents

- 12 months of fictional monthly time-series rows (Nov 2025–Oct 2026)
- 5 datasets: Sales Orders, Operating Expenses, Inventory Valuation, Invoices AR/AP, Service Jobs
- 6 metric definitions with formulas/caveats
- Executive dashboard widgets, one saved report, one alert rule, audit event

## Tests

```bash
cd backend
.venv\Scripts\activate   # or source .venv/bin/activate
pytest -q
```

Coverage includes: `/health`, demo login + roles, org-scoped datasets, KPI engine vs seed expectations, dashboard KPIs, CSV import preview, drill, export, viewer forbidden on import, **AI auth**, **ask-metrics with retrieved values**, **insufficient-data paths**, weekly summary, Metric Story claim links, AI read-only (no dataset mutation).

## Milestones

1. **Foundation (done):** env, Compose Postgres, models/migrations, demo auth, seed, health + auth/tenant smoke tests.
2. **Core data & CRUD (done):** datasets/rows/export, CSV import wizard, metric definitions, deterministic KPI engine + unit tests, executive dashboard + drill, org-scoped mutation roles.
3. **AI + differentiator (done):** DemoAIProvider + optional Ollama, ask-metrics, weekly/period summary, Metric Story, Insights web UI, AI tests.
4. **Polish:** charts, dashboard layout customization, alerts UX, mobile offline cache + share, demo reset, E2E/CI gates.

## Known limitations / backlog (M4)

- Chart widgets and dashboard layout customization not polished.
- Saved reports UI is minimal (CSV export available).
- Demo auth is prototype-grade; no hosted IdP.
- Mobile offline cache and NL question are backlog.
- Seed cadence is monthly; “weekly summary” compares equal-length periods (default latest month vs prior).
- No connectors to Inventory, CRM, Field Service, or Invoice AI.
- See [MVP_SPEC.md](./MVP_SPEC.md) for full backlog.

## API surface (Milestone 3)

| Group | Status |
|-------|--------|
| `/health` | Live |
| `/api/v1/auth/demo-login`, `/auth/me` | Live (demo) |
| `/api/v1/datasets` | List/get/patch, rows, CSV export |
| `/api/v1/imports` | Upload → mapping → preview → commit |
| `/api/v1/metric-definitions` | List/get (formula, sources, caveats) |
| `/api/v1/metrics` | Compute by date range, drill, CSV export |
| `/api/v1/dashboards` | List/get/default with live KPI widgets |
| `/api/v1/reports` | List + metrics CSV export |
| `/api/v1/ai/ask-metrics` | Live (auth; allowlisted tools + DemoAI) |
| `/api/v1/ai/weekly-summary` | Live (period comparisons) |
| `/api/v1/ai/metric-story` | Live (Metric Story differentiator) |
| `/api/v1/alerts` | Coming Soon stub |

See [MVP_SPEC.md](./MVP_SPEC.md) for roles, entities, and acceptance criteria.
