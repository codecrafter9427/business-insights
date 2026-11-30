# Improvement Backlog — Documented Gaps Only

Items below are **already acknowledged** in product docs (`README.md`, `MVP_SPEC.md`, `CONNECTORS.md`, `BACKUP.md`) or visible in code. Phase 1 does not implement them.

## Product / UX

| Gap | Evidence |
|-----|----------|
| Saved reports / saved filters UX minimal | `MVP_SPEC` M4 item still open; reports = list + CSV |
| Metric Story / weekly summary not on Android | README M5; mobile only Ask + breakdown/drill |
| Mobile charts / alerts / layout customization | Deferred in MVP_SPEC M5 |
| iOS native UI | KMP shared models ready; UI deferred |
| Coming Soon pages for unfinished web surfaces | `web/src/components/ComingSoon.tsx` pattern |

## Data / metrics

| Gap | Evidence |
|-----|----------|
| Only six allowlisted KPIs | `kpi_engine.METRIC_SOURCES` |
| `gross_margin` not connector-mapped | `CONNECTOR_DATASET_FOR_METRIC` omits it; CONNECTORS.md |
| Seed is monthly; “weekly summary” naming mismatch | `metric_tools` cadence_note; README |
| Connector sync on-demand only (no scheduler) | CONNECTORS.md / sync API |
| Sync-run retention not auto-pruned | `CONNECTOR_SYNC_RUN_RETENTION_DAYS` guidance only |
| Adapter period fallback to demo last month when producer omits period | `adapters._DEMO_FALLBACK_PERIOD` |

## Security / ops

| Gap | Evidence |
|-----|----------|
| Demo auth not production / no hosted IdP | README, `security.py` docstring |
| Not a security certification or GA | README / main.py description |
| Managed PITR / secret manager not implemented | BACKUP.md “production notes” |
| Key rotation requires reconnect (no silent re-encrypt) | CONNECTORS.md |

## Engineering

| Gap | Evidence |
|-----|----------|
| No instrumented Android UI tests in CI | CI only `assembleDebug` |
| Breakdown UI formats values as currency always | `BreakdownScreen.kt` |
| Metric snapshots table underused vs live compute | Entity exists; dashboard uses live KPI |
| Ollama narrative is soft polish; structured facts always from Demo path | `ollama.py` |

## Explicit non-goals (do not “fix” in Phase 1)

- Paid LLM / BI SaaS
- Inventing new KPI codes for interview demos
- Sibling DB coupling
- UI modernization (separate phase)

## Sensible next engineering themes (if a later phase starts)

1. Production auth (OIDC) + secret manager for vault key  
2. Scheduled connector sync + sync-run pruning job  
3. Mobile Metric Story (reuse web AI endpoints)  
4. Saved reports UX  
5. iOS Compose Multiplatform or SwiftUI against shared models  
6. Stronger typed measures (JSON Schema validation on import/sync)  

Only pursue when product priorities say so—this file is a backlog, not a commitment.
