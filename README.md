# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Milestone 2 complete (datasets/import wizard, metric definitions, deterministic KPI engine + executive dashboard, drill-to-rows, CSV export, org-scoped auth). Metric Story AI and chart polish are **Coming Soon** (M3).

## Purpose

Portfolio MVP for executive dashboards, metric definitions, CSV-backed datasets, saved reports, alerts, and explainable AI summaries (“Metric Story”). The first MVP uses its **own seeded demo dataset** and CSV import. Optional connectors to other portfolio products are a later milestone—**no cross-product coupling** in this product.

## Stack

| Layer | Technology |
|-------|------------|
| Web | Next.js + TypeScript |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| API | REST JSON under `/api/v1` |
| Database | PostgreSQL (UUID PKs, UTC timestamps) |
| AI | `AIProvider` + `DemoAIProvider` stubs; Ollama adapter stub (no paid APIs) |
| Mobile | Kotlin Multiplatform shared logic + native Android UI (iOS UI follow-up) |

## Local setup

### Prerequisites

- Docker Desktop (PostgreSQL via Compose)
- Python 3.11+
- Node.js 20+
- Android Studio / JDK 17 (for mobile; optional for M2)
- Optional: [Ollama](https://ollama.com) with a local open model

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

### 5. Mobile (Android) — optional for M2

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

**Roles:** Admin/Analyst can import and mutate; Viewer is read-only (dashboard/datasets/metrics).

## Milestone 2 demo steps

1. Start Postgres, migrate, seed, and run API on port **8005**; run web on **3005**.
2. Sign in as `demo@insights.example.com` / `demo`.
3. **Dashboard** — set date range (default covers seeded Nov 2025–Oct 2026). Confirm six KPI cards (revenue, expenses, gross margin, receivables, inventory value, service completion) with formula, sources, and caveats.
4. Click **Drill** on Revenue to see underlying Sales Orders rows; **Export CSV** for metric values.
5. **Datasets** — open Sales Orders, browse rows, export CSV.
6. **Metrics** — inspect each definition’s formula / source fields / caveats.
7. **Imports** — upload a small CSV into Sales Orders (columns like `period,channel,revenue,units,cogs`). Map columns, preview (invalid rows listed), commit, and check the import summary.
8. Sign in as `viewer@insights.example.com` — dashboard works; import is blocked.

Sample CSV for import (one valid month + one bad row):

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

Coverage includes: `/health`, demo login + roles, org-scoped datasets, KPI engine vs seed expectations, dashboard KPIs, CSV import preview (invalid rows), drill, CSV export, viewer forbidden on import.

## AI setup

- All generative AI goes through `AIProvider` on the backend.
- `DemoAIProvider` returns deterministic stub responses when Ollama is unavailable.
- `OllamaAIProvider` is a stub adapter for a locally downloaded open model.
- No paid LLM, OCR, analytics, or hosted SaaS is required.
- AI may explain and summarize metrics; it must **not** mutate financial/business records.
- KPI aggregation is deterministic backend code (`app/services/kpi_engine.py`).

## Milestones

1. **Foundation (done):** env, Compose Postgres, models/migrations, demo auth, seed, health + auth/tenant smoke tests.
2. **Core data & CRUD (done):** datasets/rows/export, CSV import wizard, metric definitions, deterministic KPI engine + unit tests, executive dashboard + drill, org-scoped mutation roles.
3. **Vertical slice + AI:** charts, layout customization, Metric Story / ask-metrics / weekly-summary via DemoAI/Ollama.
4. **Polish:** alerts UX, mobile offline cache + share, demo reset, E2E/CI gates.

## Known limitations / backlog (M3–M4)

- Metric Story / ask-metrics / weekly-summary remain stubs.
- Chart widgets and dashboard layout customization not polished.
- Saved reports UI is minimal (CSV export available).
- Demo auth is prototype-grade; no hosted IdP.
- Mobile offline cache and NL question are backlog.
- No connectors to Inventory, CRM, Field Service, or Invoice AI.
- See [MVP_SPEC.md](./MVP_SPEC.md) for full backlog.

## API surface (Milestone 2)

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
| `/api/v1/alerts`, `/api/v1/ai/*` | Coming Soon stubs |

See [MVP_SPEC.md](./MVP_SPEC.md) for roles, entities, and acceptance criteria.
