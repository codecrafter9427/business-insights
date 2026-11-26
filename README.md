# Business Insights

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity.

**Status:** Scaffold / Milestone 1 skeleton. Core KPI calculations, CSV import, charts, and real AI metric Q&A are **not** implemented yet.

## Purpose

Portfolio MVP for executive dashboards, metric definitions, CSV-backed datasets, saved reports, alerts, and explainable AI summaries (“Metric Story”). The first MVP uses its **own seeded demo dataset** and CSV import. Optional connectors to other portfolio products are a later milestone—**no cross-product coupling** in this repo.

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
- Android Studio / JDK 17 (for mobile)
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

PostgreSQL listens on `localhost:5436` by default (see `.env.example`).

### 3. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
# Alembic + seed are placeholders until Milestone 1 is completed:
# alembic upgrade head
# python -m scripts.seed
uvicorn app.main:app --reload --port 8005
```

Health check: `GET http://localhost:8005/health`

### 4. Web

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3005`. Demo login is a client-side placeholder (see credentials below).

### 5. Mobile (Android)

```bash
cd mobile
# Open in Android Studio, or:
./gradlew :androidApp:assembleDebug
```

## Demo credentials (placeholder)

| Field | Value |
|-------|--------|
| Email | `demo@insights.example.com` |
| Password | `demo` |

Auth is a **demo login placeholder** only—not production security.

## AI setup

- All generative AI goes through `AIProvider` on the backend.
- `DemoAIProvider` returns deterministic stub responses when Ollama is unavailable.
- `OllamaAIProvider` is a stub adapter for a locally downloaded open model.
- No paid LLM, OCR, analytics, or hosted SaaS is required.
- AI may explain and summarize metrics; it must **not** mutate financial/business records.
- KPI aggregation and calculations remain deterministic code (not yet implemented).

## Milestones

1. **Scaffold (current):** repo layout, Compose Postgres, FastAPI health + `/api/v1` stubs, web Coming Soon shell, Android KPI stubs, docs.
2. **Core data & CRUD:** migrations, seed (12 months, 5 datasets, 6 metric definitions), auth, datasets/imports/metrics APIs.
3. **Vertical slice:** CSV import wizard, KPI cards + charts from seed, drill-to-rows, Metric Story differentiator via DemoAI/Ollama.
4. **Polish:** tests, lint/type checks, mobile offline cache, demo recording, documented limitations.

## Known limitations

- No CSV import wizard, KPI calculations, charts, or real AI metric Q&A yet.
- Demo auth is insecure; tenant authorization not enforced.
- Alembic revision and seed scripts are placeholders.
- Mobile is Android-first shell only; iOS UI is backlog.
- No connectors to Inventory, CRM, Field Service, or Invoice AI.
- Prototype security only—see `MVP_SPEC.md` backlog.

## API surface (planned)

`/datasets`, `/imports`, `/metrics`, `/metric-definitions`, `/dashboards`, `/widgets`, `/reports`, `/alerts`, `/ai/ask-metrics`, `/ai/weekly-summary`, `/ai/metric-story`

See [MVP_SPEC.md](./MVP_SPEC.md) for roles, entities, acceptance criteria, and backlog.
