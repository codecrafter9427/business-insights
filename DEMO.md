# Business Insights — Demo checklist (Milestone 6)

Scripted walkthrough for recording or live review. No paid APIs or BI SaaS.
Default path remains seed + CSV; connectors stay off unless you enable them.

## Prerequisites

- Docker Desktop running
- Ports free: Postgres `5437`, API `8005`, web `3005`
- Optional: Android emulator + JDK 17 for mobile Ask → breakdown → drill

## Start stack

```bash
cd products/business-insights
cp .env.example .env   # if needed
docker compose up -d

cd backend
# activate venv, then:
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8005

# other terminal
cd web
npm install
npm run dev
```

Open `http://localhost:3005` · Sign in `demo@insights.example.com` / `demo`.
Health: `GET http://localhost:8005/health` → `0.6.0-m6`.

## Checklist

### A. Dashboard polish (M4 regression)

1. [ ] Open **Dashboard**. Confirm six KPI cards for Nov 2025–Oct 2026 with formula/sources/caveats.
2. [ ] Confirm charts: **Revenue trend**, **Revenue by channel**, **Expenses by category** (if visible), **Service funnel**.
3. [ ] Use date presets (**Last 3 mo**, **Oct 2026**) — KPIs and charts update.
4. [ ] Click **Drill** on Revenue — underlying sales rows appear; Close.
5. [ ] **Export CSV** downloads `metrics.csv`.

### B. Layout customization

6. [ ] Click **Customize layout**.
7. [ ] Hide one KPI (e.g. Inventory), move Revenue Down, **Save layout**.
8. [ ] Confirm hidden widget is gone from the board; remaining order matches.
9. [ ] Customize again → Show the hidden widget → Save.

### C. Alerts (in-app only)

10. [ ] Open **Alerts**. Confirm seeded rules list.
11. [ ] **Evaluate** for full seed range — at least one firing (High expenses) is triggered.
12. [ ] As admin/analyst, create a rule (e.g. inventory below a huge threshold) — it appears and triggers.
13. [ ] Disable a rule — it no longer evaluates as active.
14. [ ] Confirm there is **no** push/SMS/email dependency.

### D. Demo reset

15. [ ] On Dashboard, **Demo reset** (admin only) — confirm dialog, then success notice.
16. [ ] Or CLI: `cd backend && python -m scripts.demo_reset`
17. [ ] Re-check dashboard KPIs match seed baseline.

### E. AI web (M3 regression)

18. [ ] **Insights** → Ask `What was our revenue last month?` — retrieved value + range.
19. [ ] Ask `What is our EBITDA?` — insufficient data.
20. [ ] Weekly summary + Metric Story still work.

### F. Mobile Android — NL Ask → breakdown → drill (M5)

21. [ ] Sync project in Android Studio (see README § Mobile) or `gradlew.bat :androidApp:assembleDebug`.
22. [ ] Run API on host `8005`; start app on emulator (`10.0.2.2:8005`).
23. [ ] Sign in with demo credentials — KPI cards load from API.
24. [ ] Tap **Ask metrics** → ask `What was our revenue last month?` — answer shows verified **metric** + **period**.
25. [ ] Tap **Open breakdown** — dimensions list for that Ask `date_range` (not home dates unless they match).
26. [ ] Tap **View source rows** — drill page with dataset / period / measures; Next/Prev if many rows.
27. [ ] Ask `What is our EBITDA?` — insufficient data; **no** Open breakdown CTA.
28. [ ] Back to home → tap a KPI card → drill for the **home** date range.
29. [ ] Airplane mode / kill API / offline session → Ask or drill shows a clear live-API error; cached KPIs still show **last updated**.
30. [ ] Confirm Metric Story / weekly are **not** required on mobile (web-only).

### G. Connectors (M6/M7 — optional)

31. [ ] With `CONNECTORS_ENABLED=false`, open **Connectors** — page shows flag off; seed KPIs unchanged.
32. [ ] **Backup** Postgres (BACKUP.md). Set a **strong** `CONNECTOR_CREDENTIALS_KEY` (≥24, not placeholder) + `CONNECTORS_ENABLED=true`; restart API. Confirm `GET /ready` → vault ok. (Weak key → API refuses connectors / `/ready` not_ready.)
33. [ ] Sibling smoke curls from CONNECTORS.md (Inventory/CRM/Field/Invoice) with each `INSIGHTS_CONNECTOR_TOKEN`.
34. [ ] Admin creates Inventory connection to `http://localhost:8000`; Connect → **Health** → **Sync now**.
35. [ ] Dashboard shows connector status banner; Inventory KPI caveats may show `Source: inventory_ai` after sync.
36. [ ] Stop sibling API → Sync fails gracefully; seed/CSV still available for other KPIs.
37. [ ] **Demo reset** clears connector connections/creds/datasets.

### H. Quality gates

38. [ ] `cd backend && pytest -q` green.
39. [ ] `cd web && npm run typecheck` and `npm run lint` green.
40. [ ] `cd mobile && gradlew.bat :androidApp:assembleDebug` succeeds (CI gate).
41. [ ] `GET /health` → `0.7.0-m7`; `GET /ready` reports database.

## Demo credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | `demo@insights.example.com` | `demo` |
| Analyst | `analyst@insights.example.com` | `demo` |
| Viewer | `viewer@insights.example.com` | `demo` |

## Stop

```bash
# Ctrl+C API and web
docker compose down
```
