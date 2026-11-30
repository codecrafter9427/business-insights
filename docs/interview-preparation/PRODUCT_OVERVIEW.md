# Product Overview — Business Insights

## One-liner

Trustworthy small-business reporting across sales, expenses, inventory, invoices, and service operations—without enterprise BI complexity. Portfolio MVP; health version **`0.7.0-m7`**.

## Problem it solves

Operators need executive KPIs with **formula, sources, and caveats**—not opaque AI-generated numbers. Business Insights computes metrics from org-scoped dataset rows (seed, CSV, or optional sibling sync) and uses AI only to **explain retrieved facts**.

## What shipped (M1–M7)

| Milestone | Outcome |
|-----------|---------|
| M1 | Foundation: org/users, seed datasets, metric definitions, Postgres + Alembic |
| M2 | Datasets, CSV import wizard, KPI engine, dashboard, drill, org auth |
| M3 | Ask-metrics, weekly summary, **Metric Story**; DemoAI + optional Ollama |
| M4 | Charts (trend/breakdown/funnel), layout reorder/hide, alerts, demo reset |
| M5 | Android NL Ask → breakdown → drill; offline KPI cache |
| M6 | Optional sibling connectors (HTTP consumer) |
| M7 | Vault fail-closed, CI, `/ready`, backup/ops docs, hardening |

**Not claimed:** security certification or GA.

## Stack

| Layer | Technology | Path |
|-------|------------|------|
| Web | Next.js + TypeScript; free SVG/CSS charts | `web/` |
| API | FastAPI, Pydantic, SQLAlchemy 2, Alembic | `backend/app/` |
| DB | PostgreSQL 16 (Docker Compose) | `docker-compose.yml` |
| AI | `AIProvider` protocol; default `DemoAIProvider`; optional Ollama | `backend/app/ai/` |
| Mobile | KMP shared models + Android Compose UI | `mobile/` |

## Ports (local)

| Service | Port |
|---------|------|
| Postgres | `5437` |
| API | `8005` |
| Web | `3005` |
| Sibling producers (when used) | Inventory `8000`/`8001`, Sales CRM `8002`, Field `8003`, Invoice `8004` |

## Default data path

1. **Seed** (`backend/scripts/seed.py` + `seed_math.py`): 12 months Nov 2025–Oct 2026, 5 datasets, 6 metric definitions.
2. **CSV import** (`services/csv_import.py`, `/api/v1/imports`).
3. **Optional connectors** (`CONNECTORS_ENABLED=false` by default): pull sibling summaries into local `Connector · …` datasets.

## Six KPIs (never invent beyond these)

| Code | Seed dataset | Aggregation (`kpi_engine.METRIC_SOURCES`) |
|------|--------------|-------------------------------------------|
| `revenue` | Sales Orders | sum `revenue` |
| `expenses` | Operating Expenses | sum `amount` |
| `gross_margin` | Sales Orders | (revenue − cogs) / revenue |
| `receivables` | Invoices AR/AP | last-period sum `receivables` |
| `inventory_value` | Inventory Valuation | last-period sum `on_hand_value` |
| `service_completion_rate` | Service Jobs | completed / opened |

## Roles

| Role | Capabilities |
|------|----------------|
| Admin | Full mutate + demo reset + connector connect/disconnect |
| Analyst | Import, layout, alerts, sync/health (not connect) |
| Viewer | Read dashboards/KPIs/AI; no mutate |

Demo auth only (HMAC bearer + PBKDF2). Credentials in `README.md`.

## Clients

- **Web:** dashboards, imports, insights (ask/weekly/story), alerts, connectors page, reports CSV.
- **Android:** demo login, KPI home, Ask metrics, breakdown, drill, share, offline cache. Metric Story / weekly are **web-only** for M5.

## Sibling dependency model

Insights **consumes** documented HTTP producer contracts (`insights-connector/v1`). No shared databases. See `CONNECTORS.md` and `BACKEND_DEEP_DIVE.md`.

## Hard product rule

> KPI math is deterministic backend code. AI cannot invent figures or mutate financial records. Insufficient data is an explicit API outcome.
