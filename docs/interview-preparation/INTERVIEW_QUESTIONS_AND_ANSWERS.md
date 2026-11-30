# Interview Questions and Answers — Business Insights

Answers are grounded in the `0.7.0-m7` codebase. Prefer citing paths aloud when useful.

---

### 1. What is Business Insights in one sentence?
A portfolio MVP for trustworthy small-business KPIs and explainable AI summaries over seed/CSV (and optional sibling HTTP sync)—without inventing figures or depending on paid BI/LLM APIs.

### 2. What is the current version and where is it defined?
`0.7.0-m7` in `backend/app/main.py` (`APP_VERSION`), returned by `/health` and `/ready`.

### 3. Which ports does local demo use?
Postgres `5437`, API `8005`, web `3005`—chosen to avoid sibling products on `8000–8004`.

### 4. What is the stack?
Next.js/TS web, FastAPI + SQLAlchemy + Alembic + PostgreSQL, DemoAI/optional Ollama, KMP shared + Android Compose.

### 5. How many KPIs exist and what are they?
Six: `revenue`, `expenses`, `gross_margin`, `receivables`, `inventory_value`, `service_completion_rate` (`kpi_engine.METRIC_SOURCES`).

### 6. Why won’t the product answer “What is our EBITDA?”
EBITDA is not allowlisted. `detect_metric_code` fails → `insufficient_data` with supported codes listed. AI must not invent it.

### 7. Where does KPI math live?
`backend/app/services/kpi_engine.py` — deterministic aggregation modes on `DatasetRow` measures.

### 8. Can the LLM change financial records?
No. AI endpoints are read-only; `test_ai.py` asserts datasets are not mutated.

### 9. How does Ask-metrics work end-to-end?
`ai.py` builds a tool bundle via `metric_tools.build_ask_tool_bundle` (detect metric/period → `compute_kpi`), attaches `_tool_bundle`, then `DemoAIProvider` narrates facts only.

### 10. What is Metric Story?
A traceable narrative: what changed, dimensional evidence, investigate-next. Claims link to metric + date range; facts vs hypotheses separated (`demo.metric_story`, MVP_SPEC).

### 11. DemoAI vs Ollama?
Default DemoAI needs no network. Ollama optionally polishes prose but keeps Demo structured facts; on failure falls back to demo (`ollama.py`).

### 12. Why tools-first AI?
So numbers always come from allowlisted retrieval before any generative step—eliminates hallucinated KPIs as a class of bug.

### 13. How is multi-tenancy enforced?
Org-scoped models + principal `organization_id`; cross-org reads return not-found; second seeded org for tests.

### 14. How does demo auth work?
PBKDF2 password hashes + HMAC-SHA256 bearer tokens (12h TTL) in `security.py`. Prototype only.

### 15. What roles exist?
Admin, Analyst, Viewer. Mutations require admin/analyst (`RequireMutator`). Viewer can read AI/KPIs.

### 16. Describe aggregation modes.
`sum`, `last_sum` (latest period only), `margin` ((rev−cogs)/rev), `ratio` (num/den). Used for flows vs balances vs rates.

### 17. Why `last_sum` for inventory and receivables?
They are point-in-time balances; summing all months would double-count stock/AR levels.

### 18. How do connectors affect KPI source selection?
If connectors enabled and `connector_prefer_synced`, prefer `Connector · …` datasets; if empty, fall back to seed/CSV (`load_dataset_rows_with_source`).

### 19. Do connectors share sibling databases?
No. HTTP GET under `/api/v1/connectors/insights/v1/…` only; results written to local tables.

### 20. How are sibling tokens stored?
Fernet-encrypted in `connector_credentials.ciphertext`; never returned in list APIs; UI may show `token_hint`.

### 21. What is fail-closed vault?
With `CONNECTORS_ENABLED=true`, key must be ≥24 chars and not a documented placeholder—checked at startup, encrypt, and `/ready`.

### 22. How do you prevent SSRF via connectors?
Allowlisted base URLs, no URL-embedded credentials, HTTPS required for non-localhost, timeouts, no redirects (`connectors/client.py`).

### 23. What happens if a sibling is down during sync?
`ConnectorSyncRun` failed/error; connection degraded/error; dashboard continues on seed/CSV for missing data.

### 24. Which sibling maps to which KPI?
Inventory→`inventory_value`; CRM→`revenue`; Field→`service_completion_rate`; Invoice→`expenses`+`receivables` (`registry.py` / CONNECTORS.md).

### 25. Why isn’t gross_margin on connectors?
No dedicated connector dataset mapping; remains seed/CSV unless sales rows include COGS from a producer that supplies it.

### 26. How does normalize_summary avoid inventing figures?
Maps only keys present in producer JSON; missing codes → `partial` / `missing_codes` (`adapters.py` docstring).

### 27. What provenance fields land on synced rows?
`dimensions.source_product`, `last_synced_at`, `connection_id`; caveats may show `Source: …`.

### 28. Android Ask → breakdown → drill: which APIs?
`POST /ai/ask-metrics`, `GET /metrics/{code}/breakdown`, `GET /metrics/{code}/drill` — same as web.

### 29. Why must breakdown use Ask’s date_range?
So dimensional slices match the verified period the answer cited—not a different home filter (`ANDROID_MOBILE_DEEP_DIVE.md` / AskMetricsScreen).

### 30. What does offline mode allow?
Read-only cached KPIs with last-updated time. Ask/breakdown/drill require live API (`DemoAuth.OFFLINE_TOKEN` gate).

### 31. Emulator networking detail?
`ApiConfig.DEFAULT_BASE_URL = http://10.0.2.2:8005` maps to host loopback.

### 32. Why HttpURLConnection on Android?
No paid SDKs; lightweight client in shared androidMain; CI only needs assembleDebug.

### 33. How is the fact table modeled?
`dataset_rows` with JSON `dimensions`/`measures`, unique `(dataset_id, period_date, dimension_key)`.

### 34. Seed window?
Twelve months from Nov 2025 through Oct 2026 (`seed_math.SEED_MONTHS`).

### 35. How do you test KPI correctness?
`seed_math` expected values vs `compute_metric_value` and API (`test_kpi_engine.py`).

### 36. Import wizard key acceptance criterion?
Preview reports invalid rows before commit (`test_imports.py`, MVP_SPEC).

### 37. Chart strategy?
Server computes trend/breakdown/funnel; web renders free SVG/CSS—no Tableau/Looker dependency.

### 38. Alerts design?
In-app threshold rules evaluated in-process; no SMS/email/push vendor.

### 39. Demo reset behaviour?
Admin-only; clears demo orgs including connectors and re-seeds (`demo_reset` / `/demo/reset`).

### 40. Difference between `/health` and `/ready`?
Liveness vs readiness (DB + vault when connectors on). Ready returns 503 when not ready.

### 41. CI coverage?
Pytest connectors off/on; web typecheck+lint; mobile assembleDebug (`.github/workflows/ci.yml`).

### 42. What would you say is the main technical risk of connectors?
Producer contract drift (path/key names) → partial sync; mitigated by path fallbacks, missing_codes, seed fallback, smoke curls.

### 43. How would you add a seventh KPI safely?
Add `METRIC_SOURCES` entry + metric definition seed + tests vs expected math + aliases; optionally connector mapping. Never let AI invent it first.

### 44. Why JSON measures instead of typed columns?
Flexibility across seed/CSV/connector shapes; tradeoff is validation in app code/tests.

### 45. Weekly summary vs weekly grain?
Seed is monthly; endpoint compares equal-length periods (default latest vs prior month)—documented cadence_note.

### 46. How are CORS and web API base configured?
`cors_origins` default `http://localhost:3005`; web `NEXT_PUBLIC_API_BASE_URL` default `http://localhost:8005`.

### 47. Mobile vs web feature gap?
Web has Story/weekly/connectors/alerts/layout; mobile focuses Ask+breakdown+drill+KPI cache.

### 48. Key rotation for connector vault?
Change `CONNECTOR_CREDENTIALS_KEY`, restart, disconnect/reconnect each sibling—old ciphertext unreadable.

### 49. Backup before enabling connectors?
`pg_dump` via Compose (`BACKUP.md`); restore path documented; demo reset ≠ restore.

### 50. What is `ConnectorSyncRun` for?
Audit trail: status, rows_written, http_statuses, partial, missing_codes, errors—without storing secrets.

### 51. How does Field Service map a rate-only summary?
If only completion rate exists, adapter scales rate onto completed/opened with `rate_scaled` dimension—ratio from verified rate, not arbitrary absolute job counts invented beyond that scale.

### 52. Org isolation test idea?
Login as Acme sandbox user; Northwind dataset id returns not found (`test_auth_tenant.py`).

### 53. Why separate MetricDefinition from live compute?
Definitions carry formula/caveats for UI/trust; engine remains single source of numeric truth from rows.

### 54. What does “no paid APIs” constrain?
No OpenAI/Anthropic, no paid BI SaaS, no paid push—DemoAI/Ollama local, SVG charts, in-app alerts.

### 55. How would you debug a KPI that suddenly shows connector caveats?
Check `CONNECTORS_ENABLED`, last sync run, dataset name on drill (`dataset_name`), row dimensions `source_product`.

### 56. Viewer tries to import CSV—what happens?
Forbidden (mutator role required)—covered in import/auth tests.

### 57. Analyst vs admin on connectors?
Admin create/connect/disconnect; analyst can health/sync; viewer read sync-runs/list.

### 58. What is the Android navigation model?
Sealed route stack in `MainActivity`: Home / Ask / Breakdown(ref) / Drill(ref).

### 59. How are claim links represented?
`formatting.claim_link(metric, start, end)` attached to facts/hypotheses for traceability.

### 60. Biggest tradeoff you’d defend in an interview?
Preferring deterministic tools + insufficient_data over a flashy unconstrained LLM BI chat—trust and demo reliability for a financial-adjacent product.

---

**Count:** 60 Q&A pairs.
