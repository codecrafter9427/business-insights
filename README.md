# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Milestone 4 complete (charts, layout customization, in-app alerts, demo reset, Android KPI API polish, tests, DEMO.md).

## Purpose

Portfolio MVP for executive dashboards, metric definitions, CSV-backed datasets, saved reports, threshold alerts, and explainable AI summaries (“Metric Story”). The first MVP uses its **own seeded demo dataset** and CSV import. Optional connectors to other portfolio products are a later milestone—**no cross-product coupling** in this product.

## Stack

| Layer | Technology |
|-------|------------|
| Web | Next.js + TypeScript (SVG charts — no paid BI SaaS) |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| API | REST JSON under `/api/v1` |
| Database | PostgreSQL (UUID PKs, UTC timestamps) |
| AI | `AIProvider` + deterministic `DemoAIProvider` (default); optional local Ollama |
| Mobile | KMP shared models + native Android UI (HttpURLConnection client) |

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

Health check: `GET http://localhost:8005/health` → version `0.4.0-m4`.

Demo reset (re-seed):

```bash
python -m scripts.demo_reset
# or POST /api/v1/demo/reset as admin
```

### 4. Web

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3005`. Quality gates:

```bash
npm run typecheck
npm run lint
```

### 5. Mobile (Android)

#### Android Studio sync

1. Open Android Studio → **File → Open** → select `products/business-insights/mobile` (the Gradle root with `settings.gradle.kts`).
2. Trust the project if prompted. Wait for Gradle sync (`:shared`, `:androidApp`).
3. If sync fails: **File → Sync Project with Gradle Files**, or Invalidate Caches / restart.
4. Ensure JDK 17 is selected (**Settings → Build → Gradle → Gradle JDK**).
5. Start the API on the host at port **8005**. Emulator reaches it via `http://10.0.2.2:8005` (`ApiConfig.DEFAULT_BASE_URL`).
6. Run configuration: `androidApp` on an API 26+ emulator or device.
7. CLI alternative:

```bash
cd mobile
./gradlew :androidApp:assembleDebug
# Windows: gradlew.bat :androidApp:assembleDebug
```

Physical device: set `ApiConfig` / client base URL to your LAN IP instead of `10.0.2.2`.

#### Mobile behaviour (M4)

- Demo login hits `/api/v1/auth/demo-login`; falls back to offline demo session if API is down.
- KPI cards load from `/api/v1/metrics` with editable date range.
- Latest dashboard is cached read-only with a **last updated** timestamp.
- Share uses the platform share sheet (text summary).

## Demo credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | `demo@insights.example.com` | `demo` |
| Analyst | `analyst@insights.example.com` | `demo` |
| Viewer | `viewer@insights.example.com` | `demo` |

All users belong to org **Northwind Insights Demo**. A second org (**Acme Analytics Sandbox**) is seeded only for tenant-isolation tests (`admin@acme-sandbox.example.com` / `demo`).

Auth is **demo login only**—HMAC bearer tokens + PBKDF2 password hashes. Not production security.

**Roles:** Admin/Analyst can import, mutate layout/alerts, and (admin) demo-reset; Viewer is read-only.

## AI setup (works without Ollama)

Default: `AI_PROVIDER=demo` — no model download. Optional Ollama falls back to demo if unreachable. **No paid LLM APIs.**

See Insights page for ask-metrics, weekly summary, and Metric Story.

## Milestone 4 demo steps

Full scripted checklist: **[DEMO.md](./DEMO.md)**.

Short path:

1. Start Postgres, migrate, seed, API `:8005`, web `:3005`.
2. Sign in as admin.
3. **Dashboard** — presets, trend/breakdown/funnel charts, Drill, Export CSV.
4. **Customize layout** — reorder/hide → Save.
5. **Alerts** — evaluate firings; create/disable a threshold rule (in-app only).
6. **Demo reset** from dashboard or `python -m scripts.demo_reset`.
7. Optional: Android KPI refresh + offline cache + Share.

## Seed contents

- 12 months of fictional monthly time-series (Nov 2025–Oct 2026)
- 5 datasets, 6 metric definitions
- Executive dashboard: 6 KPI widgets + trend + breakdown(s) + service funnel
- Saved report stub, ≥2 alert rules, audit event

## Tests

```bash
cd backend
.venv\Scripts\activate   # or source .venv/bin/activate
pytest -q
```

Coverage includes: health, auth/tenant, KPI engine vs seed, import wizard, drill/export, AI ask/story, **charts (trend/breakdown/funnel)**, **layout reorder/hide**, **alert evaluate/create**, **demo reset admin-only**.

## Architecture (brief)

- Organization-scoped entities; mutations require admin/analyst.
- KPI math is deterministic in `kpi_engine.py` (never AI).
- Chart series/breakdown/funnel are computed server-side; web renders free SVG/CSS charts.
- Alerts evaluate thresholds in-process; no push vendor.
- Mobile shares the same backend; cache is local SharedPreferences.

## API surface (Milestone 4)

| Group | Status |
|-------|--------|
| `/health` | Live (`0.4.0-m4`) |
| `/api/v1/auth/*` | Live (demo) |
| `/api/v1/datasets` | Live |
| `/api/v1/imports` | Live |
| `/api/v1/metric-definitions` | Live |
| `/api/v1/metrics` | Compute, drill, export, **trend**, **breakdown**, **funnel** |
| `/api/v1/dashboards` | Default + **layout PATCH** (reorder/hide) |
| `/api/v1/widgets` | List + patch |
| `/api/v1/reports` | List + CSV export |
| `/api/v1/alerts` | Rules CRUD subset + **evaluate** |
| `/api/v1/ai/*` | Ask, weekly summary, Metric Story |
| `/api/v1/demo/reset` | Admin re-seed |

## Milestones

1. Foundation — done  
2. Core data & CRUD — done  
3. AI + Metric Story — done  
4. **Polish** — done (this README / DEMO.md)

## Known limitations / backlog

- Saved reports UI remains minimal (CSV export available).
- Demo auth is prototype-grade; no hosted IdP.
- Mobile NL question / deep drill UI still thin vs web.
- Seed cadence is monthly; “weekly summary” compares equal-length periods.
- No connectors to other portfolio products.
- iOS native UI deferred (KMP shared models ready).

See [MVP_SPEC.md](./MVP_SPEC.md) for entities and acceptance criteria.
