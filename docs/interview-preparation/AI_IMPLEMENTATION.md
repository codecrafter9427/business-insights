# AI Implementation — Business Insights

**Design:** Tools-first, explain-only. Deterministic metric retrieval runs in the API layer; providers narrate the attached `_tool_bundle`. No paid LLM APIs.

## Components

| Piece | Path |
|-------|------|
| Protocol + factory | `backend/app/ai/provider.py` |
| Default provider | `backend/app/ai/demo.py` (`DemoAIProvider`) |
| Optional local model | `backend/app/ai/ollama.py` (`OllamaAIProvider`) |
| Formatting / claim links | `backend/app/ai/formatting.py` |
| Allowlisted tools | `backend/app/services/metric_tools.py` |
| HTTP endpoints | `backend/app/api/v1/ai.py` |

Config: `AI_PROVIDER=demo` (default) or `ollama`; `OLLAMA_BASE_URL`, `OLLAMA_MODEL` (`core/config.py`).

## Endpoints

| Route | Tool builder | Intent |
|-------|--------------|--------|
| `POST /api/v1/ai/ask-metrics` | `build_ask_tool_bundle` | NL → one metric + period |
| `POST /api/v1/ai/weekly-summary` | `build_weekly_tool_bundle` | Equal-length period comparisons |
| `POST /api/v1/ai/metric-story` | `build_metric_story_bundle` | Change + dimensions + investigate next |

Request/response stubs: `{input, context_ids, options}` → `{result, explanation, sources, requires_confirmation}` (`schemas/common.py`).

## Pipeline (all AI routes)

```mermaid
flowchart LR
  REQ[AIRequestStub] --> BUILD[metric_tools bundle]
  BUILD --> ATTACH[options._tool_bundle]
  ATTACH --> PROV[get_ai_provider]
  PROV --> OUT[AIResponseStub]
  BUILD --> KPI[kpi_engine compute_kpi]
```

Critical: **figures exist in the bundle before any model call.** Providers must not invent metrics.

## Allowlisted tools

```text
ALLOWLISTED_TOOLS = get_metric | compare_periods | dimension_breakdown | list_metrics
```

### Metric aliases (`METRIC_ALIASES`)

Maps NL phrases (e.g. “sales”, “opex”, “AR”) → one of the six codes. Longer alias wins. Explicit `options.metric_code` overrides detection.

Unknown metric (e.g. EBITDA) → `insufficient_data` with supported codes listed.

### Period detection

- Options `start_date` / `end_date`
- NL: “last month” / “previous month” / `YYYY-MM` against seed months
- Default ask range: full seed range unless relative hint applies
- Weekly / story default: latest seed month vs prior equal period (`prior_equal_period`)

Cadence note exposed in weekly bundle: seed is **monthly**; “weekly summary” compares equal-length periods.

## DemoAIProvider behaviour

No network. Builds narratives from bundle only:

- **Ask:** fact line with value, period, row_count, formula; hypotheses explicitly non-certified; sources from facts.
- **Weekly:** per-metric delta lines; hypothesis about seasonality.
- **Metric Story:** `what_changed`, top dimension deltas as facts, largest-delta dimension as **hypothesis**, `investigate_next` drill suggestions.

Insufficient bundles return clear insufficient_data results — still no invented numbers.

## Ollama adapter behaviour

1. Always compute DemoAI structured response first (facts intact).
2. Try local `POST {ollama}/api/generate` for optional prose.
3. On failure/timeout: fallback demo; mark `provider` as `ollama-fallback-demo`.
4. On success: attach `narrative_note` / polish explanation; **keep structured facts from demo**.

So demos never require Ollama or a paid API.

## Metric Story differentiator (rules enforced in code)

From `MVP_SPEC.md` + `demo.metric_story`:

1. What changed (metric + ranges from comparisons).
2. Which dimensions may explain (retrieved deltas).
3. What to investigate next (drill suggestions).
4. Facts vs hypotheses separated.
5. Claim links via `claim_link(metric, start, end)`.
6. AI cannot mutate datasets (asserted in `test_ai.py`).

## Client surfaces

| Client | Ask | Weekly | Story |
|--------|-----|--------|-------|
| Web Insights page | Yes | Yes | Yes |
| Android Ask screen | Yes | No | No |

Mobile parses Ask response into facts/hypotheses/`insufficientData` (`InsightsApiClient.parseAskMetrics`).

## Tests (`backend/tests/test_ai.py`)

- Auth required
- Retrieved metric used in answer
- Insufficient data for unknown metric / empty period
- Weekly comparisons present
- Metric Story claims / insufficient path
- Viewer can call AI (read-only)
- AI does not mutate datasets

## Interview framing

> “We treat LLMs as a presentation layer over allowlisted metric tools. If the tool cannot retrieve a fact, the product says insufficient data—it does not hallucinate an EBITDA.”
