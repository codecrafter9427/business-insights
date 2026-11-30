# Android / KMP Mobile Deep Dive

Milestone 5 focus: **NL Ask → dimension breakdown → source-row drill**, reusing existing backend APIs. No new mobile-only endpoints and no DB migration for M5.

## Module layout

| Module | Path | Role |
|--------|------|------|
| Gradle root | `mobile/settings.gradle.kts` | `:shared` + `:androidApp` |
| Shared (common) | `mobile/shared/src/commonMain/kotlin/com/businessai/insights/` | Models, `ApiConfig`, `DemoAuth` |
| Shared (android) | `mobile/shared/src/androidMain/...` | `InsightsApiClient`, `DashboardCacheStore` |
| App UI | `mobile/androidApp/src/main/java/com/businessai/insights/` | Compose screens + `MainActivity` |

Build: `./gradlew :androidApp:assembleDebug` (JDK 17). Emulator API base: `http://10.0.2.2:8005` (`ApiConfig.DEFAULT_BASE_URL`).

## Navigation (Ask / breakdown / drill)

```mermaid
stateDiagram-v2
  [*] --> Login
  Login --> Home: live or offline session
  Home --> Ask: Ask metrics
  Home --> Drill: tap KPI card (home date range)
  Ask --> Breakdown: Open breakdown (verified metric + Ask date_range)
  Ask --> Home: Back
  Breakdown --> Drill: View source rows (same MetricPeriodRef)
  Breakdown --> Ask: Back
  Drill --> Breakdown: Back
  Drill --> Home: Back from KPI path
```

Implemented in `MainActivity.kt` as sealed `AppRoute` stack: `Home` → `Ask` → `Breakdown(ref)` → `Drill(ref)`.

### Critical period rule

- From **Ask**: breakdown/drill use `result.dateRange` from the Ask response (not the home KPI range unless they happen to match).
- From **KPI card**: drill uses the **home** editable date range.
- `MetricPeriodRef(metricCode, start, end)` carries that contract across screens.

## API client

`InsightsApiClient` (`HttpURLConnection` only — no paid SDKs):

| Method | Backend |
|--------|---------|
| `login` | `POST /api/v1/auth/demo-login` |
| `fetchKpis` | `GET /api/v1/metrics?start_date&end_date` |
| `askMetrics` | `POST /api/v1/ai/ask-metrics` |
| `fetchBreakdown` | `GET /api/v1/metrics/{code}/breakdown` |
| `fetchDrill` | `GET /api/v1/metrics/{code}/drill` |
| `health` | `GET /health` |

Paths defined in `ApiConfig.kt`. Background work via `InsightsApiClient.runAsync` (Kotlin `thread`).

## Ask metrics screen

File: `ui/AskMetricsScreen.kt`

1. Blocks if `DemoAuth.isOfflineToken` — clear error; **no invented answer**.
2. Optional metric override + optional From/To dates → `options.metric_code` / `start_date` / `end_date`.
3. Renders answer, metric code, period, facts, hypotheses, sources, provider.
4. Shows **Open breakdown** only when `!insufficientData && metric != null && dateRange != null`.
5. Insufficient data (e.g. EBITDA) → no breakdown CTA.

## Breakdown screen

File: `ui/BreakdownScreen.kt`

1. Offline token → error; no dimension invention.
2. `LaunchedEffect` loads dimensions for `ref`.
3. Lists `dimension` / `value` / `row_count` from API.
4. **View source rows** → drill with same `MetricPeriodRef`.

Note: UI formats breakdown values with `formatValue(..., "currency")` regardless of metric unit (display limitation; values still come from server).

## Drill screen

File: `ui/DrillScreen.kt`

1. Offline token → error.
2. Paginated `fetchDrill` (page size 50); Prev/Next.
3. Shows `dataset_name` when returned (seed vs `Connector · …` provenance visibility).
4. Row cards: dimension key, period date, measures/dimensions summaries.

## Offline behaviour

| Mode | Behaviour |
|------|-----------|
| Live login | Bearer token from API |
| API down at login | `DemoAuth.offlineSession` → `OFFLINE_TOKEN` |
| Offline token + Ask/breakdown/drill | Explicit live-API required error |
| KPI cache | `DashboardCacheStore` (SharedPreferences); read-only last fetch + last-updated |

Offline never fabricates KPI numbers for Ask/drill.

## Shared models (interview talking points)

- `AiModels.kt` / ask response types: facts vs hypotheses, `insufficientData`.
- `KpiModels.kt`: `KpiCard`, `MetricPeriodRef`, breakdown/drill DTOs.
- `DemoAuth.kt`: offline gate constant `offline-demo-token`.

## What mobile deliberately does not do (M5)

- Metric Story / weekly summary (web-only).
- Connectors UI, alerts, layout customization, charts.
- iOS UI (KMP common models exist; native UI deferred).
- New backend routes.

## Demo path (from DEMO.md / README)

1. API on host `:8005`, emulator uses `10.0.2.2`.
2. Sign in as demo admin.
3. Ask “What was our revenue last month?” → verified metric + period.
4. Open breakdown → View source rows.
5. Ask “What is our EBITDA?” → insufficient data; no breakdown.
6. Home KPI tap → drill for home range.
7. Airplane mode → Ask/drill error; cached KPIs still show last updated.
