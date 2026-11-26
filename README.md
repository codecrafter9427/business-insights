# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Milestone 1 complete (env, Postgres, models/migrations, demo auth, seed, health + auth/tenant smoke tests). CSV import wizard, KPI charts, and Metric Story AI are **Coming Soon**.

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
- Android Studio / JDK 17 (for mobile; optional for M1)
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

### 5. Mobile (Android) — optional for M1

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

## Seed contents (Milestone 1)

- 12 months of fictional monthly time-series rows
- 5 datasets: Sales Orders, Operating Expenses, Inventory Valuation, Invoices AR/AP, Service Jobs
- 6 metric definitions: revenue, expenses, gross_margin, receivables, inventory_value, service_completion_rate
- Executive dashboard widgets, one saved report, one alert rule, audit event

## Tests

```bash
cd backend
.venv\Scripts\activate   # or source .venv/bin/activate
pytest -q
```

Smoke coverage: `/health`, demo login (admin + analyst), `/auth/me`, org-scoped dataset list, cross-tenant 404.

## AI setup

- All generative AI goes through `AIProvider` on the backend.
- `DemoAIProvider` returns deterministic stub responses when Ollama is unavailable.
- `OllamaAIProvider` is a stub adapter for a locally downloaded open model.
- No paid LLM, OCR, analytics, or hosted SaaS is required.
- AI may explain and summarize metrics; it must **not** mutate financial/business records.
- KPI aggregation remains deterministic code (engine arrives in Milestone 2).

## Milestones

1. **Foundation (done):** `.env.example`, Compose Postgres, SQLAlchemy models, Alembic, demo auth (≥2 roles) + org scoping, seed (12 months / 5 datasets / 6 metrics), `/health`, auth/tenant smoke tests, README.
2. **Core data & CRUD:** datasets/imports/metrics APIs, deterministic KPI calculation engine + unit tests, CSV import pipeline (upload → map → preview → validate → summary).
3. **Vertical slice:** web KPI cards + charts from seed, drill-to-rows, dashboard layout customization, Metric Story + ask-metrics / weekly-summary via DemoAI/Ollama.
4. **Polish:** alerts UX, mobile offline cache + share, demo reset, E2E/demo recording, lint/type CI gates, documented limitations.

## Known limitations / backlog (M2–M4)

- No CSV import wizard UI yet (seed import job/mapping rows only).
- No live KPI calculation engine or chart widgets on web (definitions + snapshots seeded).
- Metric Story / ask-metrics / weekly-summary remain stubs.
- Demo auth is prototype-grade; no hosted IdP.
- Mobile is Android-first shell; offline cache and NL question are backlog.
- No connectors to Inventory, CRM, Field Service, or Invoice AI.
- See [MVP_SPEC.md](./MVP_SPEC.md) for full backlog.

## API surface

| Group | M1 status |
|-------|-----------|
| `/health` | Live |
| `/api/v1/auth/demo-login`, `/auth/me` | Live (demo) |
| `/api/v1/datasets` | Org-scoped list/get |
| `/api/v1/metric-definitions` | Org-scoped list/get |
| `/api/v1/metrics`, `/imports`, `/dashboards`, `/widgets`, `/reports`, `/alerts`, `/ai/*` | Coming Soon stubs |

See [MVP_SPEC.md](./MVP_SPEC.md) for roles, entities, and acceptance criteria.
