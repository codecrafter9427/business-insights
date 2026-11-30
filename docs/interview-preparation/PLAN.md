# Business Insights — Interview Preparation Plan (Phase 1)

**Scope:** Technical knowledge extraction only. No UI modernization.  
**Status:** Phase 1 complete for documentation creation.  
**Version grounding:** API health `0.7.0-m7` (`backend/app/main.py`).  
**Product root:** `products/business-insights/`

## Goals

1. Produce **code-grounded** Markdown under `docs/interview-preparation/` for interviews and walkthroughs.
2. Emphasize **metric provenance**, **no invented KPI figures**, and **sibling connector dependency** (HTTP only).
3. Cite real paths; do not invent features; do not delete existing product docs (`README.md`, `MVP_SPEC.md`, `CONNECTORS.md`, `BACKUP.md`, `DEMO.md`).

## Inspection completed

| Area | Paths reviewed |
|------|----------------|
| Product docs | `README.md`, `MVP_SPEC.md`, `CONNECTORS.md`, `BACKUP.md`, `DEMO.md`, `docker-compose.yml` |
| Backend core | `backend/app/main.py`, `core/config.py`, `core/security.py`, `core/deps.py`, `models/entities.py` |
| KPI / AI | `services/kpi_engine.py`, `services/metric_tools.py`, `services/seed_math.py`, `api/v1/ai.py`, `ai/*` |
| Connectors | `services/connectors/{registry,adapters,client,sync}.py`, `credential_vault.py`, `api/v1/connectors.py` |
| Mobile | `mobile/shared/**`, `mobile/androidApp/.../{MainActivity,AskMetricsScreen,BreakdownScreen,DrillScreen}.kt` |
| Web (surface only) | `web/src/lib/api.ts`, app routes under `web/src/app/` |
| Tests / CI | `backend/tests/*`, `.github/workflows/ci.yml` |

## Deliverables (this folder)

| File | Purpose |
|------|---------|
| `PRODUCT_OVERVIEW.md` | What it is, stack, ports, roles, milestones |
| `SYSTEM_ARCHITECTURE.md` | Layers + Mermaid diagrams |
| `ANDROID_MOBILE_DEEP_DIVE.md` | KMP Ask → breakdown → drill |
| `BACKEND_DEEP_DIVE.md` | KPI compute + connector sync path |
| `DATABASE_DESIGN.md` | Entities + Mermaid ER |
| `AI_IMPLEMENTATION.md` | Tools-first AI, DemoAI / Ollama |
| `TESTING_AND_DEBUGGING.md` | Pytest, CI, local debug |
| `TECHNICAL_DECISIONS_AND_TRADEOFFS.md` | Why choices were made |
| `INTERVIEW_QUESTIONS_AND_ANSWERS.md` | ≥50 Q&A |
| `PROJECT_WALKTHROUGH.md` | Demo / narrative script |
| `IMPROVEMENT_BACKLOG.md` | Documented gaps only |

## Non-goals (Phase 1)

- UI redesign / modernization
- New features, KPIs, or paid APIs
- Git commit / push
- Deleting or rewriting root product docs beyond reading them

## Key themes for interview readiness

1. **Deterministic KPIs** live in `kpi_engine.py`; AI only narrates retrieved facts.
2. **Six allowlisted metrics** only — unknown NL questions → insufficient data.
3. **Connectors off by default**; Fernet vault fail-closed; allowlisted sibling URLs.
4. **Sibling products are HTTP producers**; Insights never shares their databases.
5. **Mobile M5** reuses existing HTTP APIs; offline KPI cache is read-only; Ask/drill need live API.

## Gaps noted during extraction

See `IMPROVEMENT_BACKLOG.md`. Notable: saved reports UX minimal; Metric Story web-only; iOS deferred; sync on-demand only; demo auth not production-grade.
