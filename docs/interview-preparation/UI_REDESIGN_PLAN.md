# UI Redesign Plan — Business Insights (Phase 2)

**Scope:** Web (`web/`) + Android KMP UI (`mobile/`) only.  
**Out of scope:** KPI formulas, metric codes, connector logic, interview docs regen, commit/push.

## Current state (inspection)

- Dark teal shell (`globals.css`): radial “glow” gradients, Segoe/system stack, dense equal-weight KPI card grid.
- Dashboard: flat 6-card wall + chart panels; provenance badges present; drill/layout work.
- Insights: functional tabs; Metric Story is a plain panel/list — weak editorial hierarchy.
- Charts: basic SVG trend/bars/funnel; usable but uneven polish.
- Android: Material3 dark teal; utilitarian Compose screens; Ask/breakdown/drill correct but visually flat.
- Brand in nav still says “Milestone 6”.

## Visual identity

**Direction:** Premium analytics / executive BI — light analytical paper, deep ink type, restrained teal accent (keep existing brand teal `#2AA8A0`, not purple).

| Token | Intent |
|-------|--------|
| Background | Soft cool mist + subtle grid texture (not flat, not neon glow) |
| Surfaces | Warm-cool white panels with hairline borders |
| Type | Display: **Fraunces**; UI: **DM Sans** (Google Fonts) |
| Accent | Teal for CTAs / active / positive trend |
| Danger / warn | Coral / amber (existing family) |
| Motion | Page enter fade, KPI value settle, chart bar grow, story section reveal (2–3 intentional) |

**Avoid:** Purple/indigo glow, cluttered widget walls, emoji, heavy multi-shadow cards, rounded-full pill spam.

## Information hierarchy

1. **Dashboard**
   - Command bar: period + presets + actions (single strip).
   - **Primary KPI band:** first visible KPI emphasized (larger value); remaining KPIs in compact secondary grid.
   - **Trend cue:** when a matching `trend` chart widget exists for a KPI’s `metric_code`, show sparkline + period Δ from series endpoints (display-only; no new metrics).
   - Charts section as a calm 2-column rhythm; funnel/breakdown share bar language.
   - Drill panel: denser table, clearer provenance line.
2. **Insights / Metric Story**
   - Story tab → editorial layout: title, “What changed” hero statement, facts vs hypotheses columns, dimension table, investigate checklist.
   - Provider badge quiet; insufficient-data state clear but non-alarmist.
3. **Login**
   - Brand-first composition (product name dominant), short supporting line, single form — not a generic auth card dump.
4. **Shell**
   - Sidebar: brand mark + “Business Insights” + version `0.7.0-m7`; quieter nav; active state via left rule + soft fill.
5. **Android**
   - Align color tokens with web (light surfaces / teal primary).
   - Home: clearer KPI hierarchy, period chrome, Ask as primary CTA.
   - Ask: verified answer block + facts/hypotheses separation.
   - Breakdown/Drill: quieter lists, correct unit formatting where easy (breakdown should respect metric unit when known — pass unit via `MetricPeriodRef` only if already available; otherwise keep values server-truthful and avoid fake currency for ratios).

## Implementation steps

1. Land this plan.
2. Rewrite `globals.css` tokens + shared components; wire fonts in `layout.tsx`.
3. Update `AppNav`, login, dashboard, `Charts.tsx`, insights.
4. Light-touch CSS inheritance for datasets/imports/metrics/alerts/connectors/reports.
5. Android `Theme.kt` + `MainActivity` / Ask / Breakdown / Drill polish.
6. Validate: `npm run build` / typecheck, `pytest -q`, `assembleDebug` if feasible.
7. `UI_CHANGELOG.md`.

## Non-negotiables

- Do not invent KPI codes or change `kpi_engine` / AI tool math.
- Do not invent displayed numbers; sparklines/Δ only from retrieved trend series already on the dashboard payload.
- Preserve all live routes and API calls.
