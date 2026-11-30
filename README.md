# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Milestone 7 complete (security/testing/CI/monitoring/data-ops hardening; seed/CSV/DemoAI default; health `0.7.0-m7`). Not a security certification or GA claim.

## Purpose

Portfolio MVP for executive dashboards, metric definitions, CSV-backed datasets, saved reports, threshold alerts, and explainable AI summaries (“Metric Story”). Default demos use the **seeded dataset** and CSV import. Optional M6 connectors pull verified sibling summaries over HTTP into local datasets—**no sibling DB coupling**, and KPI/AI never invent figures.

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

Health check: `GET http://localhost:8005/health` → version `0.7.0-m7`.  
Readiness: `GET http://localhost:8005/ready` → DB (+ connector vault when connectors enabled).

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

#### Mobile behaviour (M5)

- Demo login hits `/api/v1/auth/demo-login`; falls back to offline demo session if API is down.
- KPI cards load from `/api/v1/metrics` with editable date range; **tap a card → drill**.
- **Ask metrics** → `POST /api/v1/ai/ask-metrics` → verified metric + period → **Open breakdown** → **View source rows** (drill).
- Breakdown/drill dates always come from the Ask response `date_range` (or the home range when opening from a KPI card).
- Offline token: KPI cache remains read-only; Ask / breakdown / drill show a clear live-API error (no invented figures).
- Share uses the platform share sheet (text summary).
- Metric Story / weekly summary remain **web-only** for M5 (not required on mobile).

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

Web Insights page: ask-metrics, weekly summary, and Metric Story. Android M5: ask-metrics + breakdown/drill only.

## Milestone 5 demo steps

Full scripted checklist: **[DEMO.md](./DEMO.md)**.

Short path (mobile focus):

1. Start Postgres, migrate, seed, API `:8005`.
2. Android: sign in as demo admin.
3. **Ask metrics** — `What was our revenue last month?` → verified metric + period.
4. **Open breakdown** → dimension list → **View source rows** (drill).
5. Ask `What is our EBITDA?` → insufficient data; no breakdown CTA.
6. Tap a KPI card → drill for the home date range.
7. Offline / offline token → Ask/drill clear error; cached KPIs still show last updated.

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
- Android Ask/breakdown/drill reuse existing HTTP APIs (no new endpoints, no migration).

## API surface (Milestone 5)

| Group | Status |
|-------|--------|
| `/health` | Live (`0.7.0-m7`) |
| `/ready` | Live (DB + optional connector vault) |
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
| `/api/v1/connectors` | M6 optional consumer (off by default) |
| `/api/v1/demo/reset` | Admin re-seed (clears connectors) |

## Milestones

1. Foundation — done  
2. Core data & CRUD — done  
3. AI + Metric Story — done  
4. Polish — done  
5. Mobile NL ask + breakdown/drill — done  
6. **Portfolio connectors + hardening** — done (see [CONNECTORS.md](./CONNECTORS.md), [BACKUP.md](./BACKUP.md))  
7. **Security / testing / CI / monitoring / data ops** — done (`0.7.0-m7`)

## Connectors (M6/M7)

- Flag: `CONNECTORS_ENABLED=false` by default.
- Encrypted sibling tokens (`CONNECTOR_CREDENTIALS_KEY`); **fail-closed** if key is default/short when connectors on.
- Allowlisted base URLs; HTTPS required for non-localhost; strict errors omit allowlist; HTTP timeouts.
- Sync → local `Connector · …` datasets with `source_product` / `last_synced_at`.
- Web **Connectors** page + dashboard badges when enabled.
- Sibling smoke curls: [CONNECTORS.md](./CONNECTORS.md).

## Known limitations / backlog

- Saved reports UI remains minimal (CSV export available).
- Demo auth is prototype-grade; no hosted IdP.
- Metric Story / weekly summary not on mobile (web only).
- Seed cadence is monthly; “weekly summary” compares equal-length periods.
- Connector sync is on-demand only; producers must expose `insights-connector/v1` (or documented fallbacks).
- iOS native UI deferred (KMP shared models ready).

See [MVP_SPEC.md](./MVP_SPEC.md) for entities and acceptance criteria.
