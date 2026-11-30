# Technical Decisions and Tradeoffs

Grounded in what the repo actually chose for M1–M7.

## 1. Deterministic KPI engine vs AI-generated metrics

**Decision:** All numeric KPIs computed in `kpi_engine.py` from `DatasetRow` measures.  
**Why:** Portfolio differentiator is trust / provenance; hallucinated financials are unacceptable.  
**Tradeoff:** Adding a new KPI requires code + seed/tests — not free-form NL metrics.

## 2. Flexible JSON fact rows vs classic star schema

**Decision:** `dataset_rows.dimensions` / `measures` JSON with uniqueness on period + dimension_key.  
**Why:** Supports seed, CSV, and connector shapes without frequent migrations.  
**Tradeoff:** Weaker DB-level typing; correctness enforced in Python + tests.

## 3. Tools-first AI with DemoAI default

**Decision:** API attaches `_tool_bundle`; `DemoAIProvider` narrates; Ollama optional polish only.  
**Why:** Demos work offline of models; no paid APIs; facts survive provider swap.  
**Tradeoff:** Narratives are template-like unless Ollama is up; not a general chat BI agent.

## 4. Six allowlisted metrics + insufficient data

**Decision:** Alias table maps NL → codes; unknown → insufficient.  
**Why:** Explicit product promise: no invented KPIs (e.g. EBITDA).  
**Tradeoff:** Users must stay within the six codes (or import data that feeds them).

## 5. Connectors as HTTP consumers, not shared DB

**Decision:** Sync sibling summaries into local connector datasets; no cross-repo DB coupling.  
**Why:** Portfolio products stay independently deployable; clear trust boundary.  
**Tradeoff:** Sync is on-demand; mapping fragility if producer keys drift; eventual consistency.

## 6. Connectors off by default + fail-closed vault

**Decision:** `CONNECTORS_ENABLED=false`; enabling requires strong Fernet secret.  
**Why:** Seed/CSV demos unchanged; avoid shipping with placeholder crypto.  
**Tradeoff:** Extra ops steps before pilot; key rotation = reconnect (no silent re-encrypt).

## 7. Prefer synced rows with seed fallback

**Decision:** `connector_prefer_synced` + empty connector → seed/CSV.  
**Why:** Dashboard never blanks when sibling is down; still prefers verified sync when present.  
**Tradeoff:** Operators must read caveats (`Source: product_key`) to know which path fed the KPI.

## 8. Demo HMAC auth instead of IdP

**Decision:** PBKDF2 + HMAC bearer tokens.  
**Why:** Zero infra for portfolio demo; multi-role + tenant tests still possible.  
**Tradeoff:** Explicitly not production security.

## 9. Free SVG charts on web; no paid BI SaaS

**Decision:** Server computes series; web renders SVG/CSS (`Charts.tsx`).  
**Why:** Cost and dependency control for portfolio.  
**Tradeoff:** Chart polish limited vs commercial BI.

## 10. KMP shared models + Android-only UI

**Decision:** Shared Kotlin models/client pieces; Compose Android app; iOS deferred.  
**Why:** Ship M5 Ask/drill on one platform; keep shared DTOs for later iOS.  
**Tradeoff:** No iOS demo; HttpURLConnection client is minimal (no Retrofit/Ktor stack).

## 11. Mobile reuses existing APIs (no M5 migration)

**Decision:** Ask/breakdown/drill hit existing routes.  
**Why:** Faster delivery; one contract for web + mobile.  
**Tradeoff:** Mobile limited to what APIs already expose (no mobile-specific Metric Story).

## 12. Offline: cache KPIs, block Ask/drill

**Decision:** SharedPreferences cache read-only; offline token cannot Ask/breakdown/drill.  
**Why:** Avoid inventing live answers offline.  
**Tradeoff:** Airplane-mode exploration limited to last cached cards.

## 13. In-app alerts only

**Decision:** Threshold evaluate in-process; no SMS/email/push vendor.  
**Why:** No paid push; keep MVP honest.  
**Tradeoff:** No real-time notification channel.

## 14. Monthly seed cadence

**Decision:** 12 monthly periods; “weekly summary” = equal-length period compare.  
**Why:** Deterministic seed math and tests.  
**Tradeoff:** Naming vs true weekly grain; documented in cadence_note / README.

## 15. Ports offset (5437 / 8005 / 3005)

**Decision:** Avoid clash with sibling portfolio products on 8000–8004.  
**Why:** Multi-product local demos.  
**Tradeoff:** Easy to misconfigure clients to wrong port.
