# UI Changelog — Business Insights Phase 2

Visual/UX modernization only. **No KPI codes, formulas, or metric compute changes.** No commit/push.

## Identity

- Light analytical paper theme (cool mist + subtle grid) replacing dark teal glow shell.
- Teal accent retained (`#0F7A74`), Fraunces + DM Sans typography.
- Motions: page enter, KPI stagger, bar-grow on breakdowns.

## Web (`web/`)

| Area | Change |
|------|--------|
| `globals.css` | Full token redesign; command-bar, featured KPI, story layout, sparklines |
| `layout.tsx` | Metadata refresh; fonts via CSS `@import` (build-safe vs `next/font` SSL) |
| `AppNav.tsx` | Brand lockup; version `0.7.0-m7` |
| `login/page.tsx` | Brand-first login composition |
| `dashboard/page.tsx` | Command bar; featured + secondary KPI hierarchy; sparkline/Δ from existing trend series; section labels |
| `Charts.tsx` | Sparkline + `trendDelta`; unique gradient ids; refined SVG styling |
| `insights/page.tsx` | Editorial Metric Story (hero / facts vs hypotheses / investigate) |

Other app pages inherit the new shell styles without API changes.

## Android (`mobile/`)

| Area | Change |
|------|--------|
| `Theme.kt` | Light Material3 scheme aligned to web teal/ink; serif headlines |
| `MainActivity.kt` | Brand-forward login; featured KPI + grid; Ask as primary CTA; bordered surfaces |
| `AskMetricsScreen.kt` | Verified-answer panel; passes `unit` into `MetricPeriodRef` |
| `BreakdownScreen.kt` / `DrillScreen.kt` | Light surfaces; breakdown formats with `ref.unit` (fix: always currency) |
| `AiModels.kt` | Optional `MetricPeriodRef.unit` (display only) |

## Validation

| Gate | Result |
|------|--------|
| `npm run typecheck` | Pass |
| `npm run lint` | Pass |
| `npm run build` | Pass (after font strategy fix) |
| `pytest -q` | **65 passed** |
| `gradlew :androidApp:assembleDebug` | **BUILD SUCCESSFUL** |

## Remaining UI debt

- Secondary pages (datasets/imports/alerts/connectors) not individually redesigned beyond global tokens.
- Fonts load from Google at runtime; offline browsers fall back to Georgia / Segoe.
- Android uses system serif/sans (no bundled Fraunces/DM Sans).
- Reports still “Soon”; no Metric Story on mobile (product scope).
- Sparkline/Δ only appear when a matching trend chart widget is on the dashboard payload.
