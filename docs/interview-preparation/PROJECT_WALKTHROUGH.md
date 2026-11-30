# Project Walkthrough — Interview / Demo Narrative

Use this as a spoken script. Numbers always come from seeded/imported/synced rows—never invent KPIs live.

## 0. Positioning (30 seconds)

“Business Insights is a portfolio MVP for trustworthy small-business reporting. We compute six allowlisted KPIs in deterministic Python, show formula and sources, and use AI only to explain retrieved facts. Default path is seed + CSV + DemoAI. Optional HTTP connectors pull sibling portfolio products into local datasets—no shared databases. Version `0.7.0-m7`.”

## 1. Boot the stack

```text
docker compose up -d          # Postgres :5437
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8005
cd web && npm run dev         # :3005
```

Show `GET /health` → `0.7.0-m7`, `GET /ready` → database ok.

## 2. Auth and tenancy

- Login `demo@insights.example.com` / `demo` (admin).
- Mention Viewer read-only vs Analyst mutate; second org for isolation tests.
- Call out demo HMAC auth — prototype, not IdP.

## 3. Dashboard provenance

- Six KPI cards for seed range Nov 2025–Oct 2026.
- Point at formula / source fields / caveats on a card.
- Change date presets → values recompute server-side.
- Drill Revenue → underlying Sales Orders rows.
- Charts: trend, channel breakdown, service funnel (SVG, no BI SaaS).

## 4. Import path (optional)

- Imports wizard: upload → map → preview invalid rows → commit.
- Emphasize validation before write.

## 5. AI differentiator (web)

1. Ask: “What was our revenue last month?” → retrieved value + period + sources.
2. Ask: “What is our EBITDA?” → **insufficient data** (not allowlisted).
3. Weekly summary → equal-length period comparisons (monthly seed).
4. Metric Story → what changed / dimensions / investigate next; facts vs hypotheses.

Message: “AI never mutates finance rows; tests assert that.”

## 6. Alerts + layout + reset

- Evaluate seeded alert (e.g. high expenses).
- Reorder/hide widgets; save layout.
- Admin demo reset restores seed baseline (clears connectors if any).

## 7. Android M5 path

1. Emulator → `10.0.2.2:8005`.
2. Ask revenue last month → Open breakdown → View source rows.
3. EBITDA → insufficient; no breakdown CTA.
4. KPI card → drill with home dates.
5. Offline token → Ask/drill error; cached KPIs + last updated remain.

## 8. Connectors (optional; flag off by default)

1. Show Connectors page with flag off — seed unchanged.
2. Backup Postgres (`BACKUP.md`).
3. Set strong vault key; `CONNECTORS_ENABLED=true`; restart; `/ready` vault ok.
4. Sibling smoke curls (`CONNECTORS.md`).
5. Connect → Health → Sync → caveats may show `Source: inventory_ai` etc.
6. Stop sibling → sync fails gracefully; other KPIs still seed-backed.
7. Fail-closed: weak key refused.

## 9. Architecture close

Draw: Clients → FastAPI → `kpi_engine` / `metric_tools` → Postgres; optional sync → sibling HTTP → local `Connector ·` datasets.

## 10. Honest limitations

Saved reports UX thin; iOS deferred; Metric Story not on mobile; demo auth; sync on-demand; not a security certification.

## Suggested timing

| Segment | Minutes |
|---------|---------|
| Pitch + boot | 2 |
| Dashboard + drill | 3 |
| AI + insufficient data | 3 |
| Mobile Ask path | 3 |
| Connectors (if asked) | 3 |
| Q&A / tradeoffs | remainder |
