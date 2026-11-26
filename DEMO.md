# Business Insights — Demo checklist (Milestone 4)

Scripted walkthrough for recording or live review. No paid APIs or BI SaaS.

## Prerequisites

- Docker Desktop running
- Ports free: Postgres `5437`, API `8005`, web `3005`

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

## Checklist

### A. Dashboard polish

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

### E. AI (regression from M3)

18. [ ] **Insights** → Ask `What was our revenue last month?` — retrieved value + range.
19. [ ] Ask `What is our EBITDA?` — insufficient data.
20. [ ] Weekly summary + Metric Story still work.

### F. Mobile (Android)

21. [ ] Sync project in Android Studio (see README § Mobile).
22. [ ] Run API on host `8005`; start app on emulator.
23. [ ] Sign in with demo credentials — KPI cards load from API.
24. [ ] Change date range → Refresh — values update.
25. [ ] Airplane mode / kill API → Refresh fails gracefully; cached read-only KPIs show **last updated** time.
26. [ ] **Share** opens system share sheet with KPI text summary.

### G. Quality gates

27. [ ] `cd backend && pytest -q` green.
28. [ ] `cd web && npm run typecheck` and `npm run lint` green (or documented).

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
