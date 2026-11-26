"""AI Milestone 3 — demo provider with retrieved metrics, insufficient data, auth."""

from __future__ import annotations

from tests.conftest import auth_header


def test_ask_metrics_requires_auth(client) -> None:
    res = client.post(
        "/api/v1/ai/ask-metrics",
        json={"input": "What was revenue last month?"},
    )
    assert res.status_code == 401


def test_weekly_summary_requires_auth(client) -> None:
    res = client.post("/api/v1/ai/weekly-summary", json={"input": "Summarize"})
    assert res.status_code == 401


def test_metric_story_requires_auth(client) -> None:
    res = client.post(
        "/api/v1/ai/metric-story",
        json={"input": "Tell me about revenue"},
    )
    assert res.status_code == 401


def test_ask_metrics_uses_retrieved_metric(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/ask-metrics",
        headers=headers,
        json={
            "input": "What was our revenue?",
            "options": {
                "start_date": "2026-10-01",
                "end_date": "2026-10-31",
            },
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    result = body["result"]
    assert result["insufficient_data"] is False
    assert result["metric"] == "revenue"
    assert result["date_range"]["start"] == "2026-10-01"
    assert result["date_range"]["end"] == "2026-10-31"
    assert result["facts"]
    assert result["facts"][0]["value"] > 0
    assert "Revenue" in result["answer"]
    assert result["provider"] in {"demo", "ollama", "ollama-fallback-demo"}
    assert body["sources"]
    assert body["requires_confirmation"] is False


def test_ask_metrics_insufficient_data_unknown_metric(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/ask-metrics",
        headers=headers,
        json={"input": "What is our EBITDA?"},
    )
    assert res.status_code == 200
    result = res.json()["result"]
    assert result["insufficient_data"] is True
    assert "Insufficient data" in result["answer"]
    assert result["facts"] == []


def test_ask_metrics_insufficient_data_empty_period(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/ask-metrics",
        headers=headers,
        json={
            "input": "What was revenue?",
            "options": {
                "metric_code": "revenue",
                "start_date": "2010-01-01",
                "end_date": "2010-01-31",
            },
        },
    )
    assert res.status_code == 200
    result = res.json()["result"]
    assert result["insufficient_data"] is True
    assert result["metric"] == "revenue"
    assert "No rows found" in result["answer"]


def test_weekly_summary_period_comparisons(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/weekly-summary",
        headers=headers,
        json={"input": "Weekly summary", "options": {}},
    )
    assert res.status_code == 200, res.text
    result = res.json()["result"]
    assert result["insufficient_data"] is False
    assert result["comparisons"]
    assert result["current_period"]["start"] == "2026-10-01"
    assert result["prior_period"]["start"] == "2026-09-01"
    assert result["facts"]
    # Each comparison has linked periods
    first = result["comparisons"][0]
    assert "current" in first and "prior" in first
    assert first["current"]["value"] is not None


def test_metric_story_traceable_claims(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/metric-story",
        headers=headers,
        json={
            "input": "Explain revenue changes",
            "options": {"metric_code": "revenue"},
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    result = body["result"]
    assert result["insufficient_data"] is False
    assert result["metric"] == "revenue"
    assert result["what_changed"]
    assert result["facts"]
    for fact in result["facts"]:
        claim = fact["claim"]
        assert claim["metric_code"] == "revenue"
        assert claim["period_start"]
        assert claim["period_end"]
    assert result["hypotheses"]
    assert result["investigate_next"]
    assert body["sources"]


def test_metric_story_insufficient_data(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/ai/metric-story",
        headers=headers,
        json={
            "input": "Explain revenue",
            "options": {
                "metric_code": "revenue",
                "start_date": "1999-01-01",
                "end_date": "1999-01-31",
            },
        },
    )
    assert res.status_code == 200
    result = res.json()["result"]
    assert result["insufficient_data"] is True
    assert result["facts"] == []


def test_ai_endpoints_allowed_for_viewer(client) -> None:
    headers = auth_header(client, email="viewer@insights.example.com")
    res = client.post(
        "/api/v1/ai/ask-metrics",
        headers=headers,
        json={
            "input": "What was expenses?",
            "options": {
                "start_date": "2026-10-01",
                "end_date": "2026-10-31",
            },
        },
    )
    assert res.status_code == 200
    assert res.json()["result"]["metric"] == "expenses"


def test_ai_does_not_mutate_datasets(client) -> None:
    headers = auth_header(client)
    before = client.get("/api/v1/datasets", headers=headers)
    assert before.status_code == 200
    total_before = before.json()["total"]
    rows_before = sum(d["row_count"] for d in before.json()["items"])

    for path, payload in [
        ("/api/v1/ai/ask-metrics", {"input": "What was revenue last month?"}),
        ("/api/v1/ai/weekly-summary", {"input": "Summarize"}),
        ("/api/v1/ai/metric-story", {"input": "revenue story"}),
    ]:
        res = client.post(path, headers=headers, json=payload)
        assert res.status_code == 200, res.text

    after = client.get("/api/v1/datasets", headers=headers)
    assert after.json()["total"] == total_before
    rows_after = sum(d["row_count"] for d in after.json()["items"])
    assert rows_after == rows_before
