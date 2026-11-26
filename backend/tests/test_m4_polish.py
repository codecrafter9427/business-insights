"""Milestone 4 — charts, layout, alerts, demo reset."""

from __future__ import annotations

from tests.conftest import auth_header


def test_metric_trend_series(client) -> None:
    headers = auth_header(client)
    res = client.get(
        "/api/v1/metrics/revenue/trend"
        "?start_date=2025-11-01&end_date=2026-10-31",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["metric_code"] == "revenue"
    assert len(body["series"]) == 12
    assert body["series"][0]["period"].startswith("2025-11")
    assert body["series"][-1]["value"] > body["series"][0]["value"]


def test_metric_breakdown_by_channel(client) -> None:
    headers = auth_header(client)
    res = client.get(
        "/api/v1/metrics/revenue/breakdown"
        "?start_date=2025-11-01&end_date=2026-10-31",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    dims = {i["dimension"] for i in items}
    assert {"web", "retail", "partner"} <= dims
    assert items[0]["value"] >= items[-1]["value"]


def test_service_funnel_chart(client) -> None:
    headers = auth_header(client)
    res = client.get(
        "/api/v1/metrics/charts/funnel"
        "?start_date=2025-11-01&end_date=2026-10-31",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    stages = [s["stage"] for s in res.json()["items"]]
    assert stages == ["Opened", "Completed", "Cancelled"]


def test_dashboard_includes_chart_widgets(client) -> None:
    headers = auth_header(client)
    res = client.get(
        "/api/v1/dashboards/default"
        "?start_date=2025-11-01&end_date=2026-10-31",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    types = {w["widget_type"] for w in res.json()["widgets"]}
    assert {"kpi", "trend", "breakdown", "funnel"} <= types
    trend = next(w for w in res.json()["widgets"] if w["widget_type"] == "trend")
    assert trend["chart"] and trend["chart"]["kind"] == "trend"
    assert len(trend["chart"]["series"]) >= 1


def test_layout_reorder_and_hide(client) -> None:
    headers = auth_header(client)
    dash = client.get("/api/v1/dashboards/default?include_hidden=true", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    widgets = body["widgets"]
    assert len(widgets) >= 2
    # Reverse order and hide the last KPI
    reordered = []
    for idx, w in enumerate(reversed(widgets)):
        reordered.append(
            {
                "id": w["id"],
                "position": idx,
                "is_visible": idx != 0,  # hide first in new order
            }
        )
    patch = client.patch(
        f"/api/v1/dashboards/{body['id']}/layout",
        headers=headers,
        json={"layout": {"columns": 3}, "widgets": reordered},
    )
    assert patch.status_code == 200, patch.text
    updated = patch.json()
    assert updated["layout"]["columns"] == 3
    hidden = [w for w in updated["widgets"] if not w["is_visible"]]
    assert len(hidden) == 1

    visible = client.get("/api/v1/dashboards/default", headers=headers).json()
    assert all(w["is_visible"] for w in visible["widgets"])
    assert len(visible["widgets"]) == len(widgets) - 1


def test_viewer_cannot_update_layout(client) -> None:
    headers = auth_header(client, "viewer@insights.example.com")
    dash = client.get("/api/v1/dashboards/default", headers=headers).json()
    res = client.patch(
        f"/api/v1/dashboards/{dash['id']}/layout",
        headers=headers,
        json={"layout": {"columns": 1}},
    )
    assert res.status_code == 403


def test_list_and_evaluate_alerts(client) -> None:
    headers = auth_header(client)
    listed = client.get("/api/v1/alerts", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] >= 2

    evaled = client.get(
        "/api/v1/alerts/evaluate"
        "?start_date=2025-11-01&end_date=2026-10-31",
        headers=headers,
    )
    assert evaled.status_code == 200, evaled.text
    body = evaled.json()
    assert body["triggered_count"] >= 1
    assert any(f["triggered"] for f in body["firings"])
    expenses = next(f for f in body["firings"] if f["metric_code"] == "expenses")
    assert expenses["condition"] == "above"
    assert expenses["current_value"] > expenses["threshold"]


def test_create_alert_rule(client) -> None:
    headers = auth_header(client, "analyst@insights.example.com")
    res = client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "name": "Inventory soft floor",
            "metric_code": "inventory_value",
            "condition": "below",
            "threshold": 999999999,
            "is_active": True,
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["metric_code"] == "inventory_value"

    evaled = client.get("/api/v1/alerts/evaluate", headers=headers).json()
    assert any(
        f["rule_name"] == "Inventory soft floor" and f["triggered"]
        for f in evaled["firings"]
    )


def test_viewer_cannot_create_alert(client) -> None:
    headers = auth_header(client, "viewer@insights.example.com")
    res = client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "name": "Nope",
            "metric_code": "revenue",
            "condition": "above",
            "threshold": 1,
        },
    )
    assert res.status_code == 403


def test_demo_reset_admin_only(client, monkeypatch) -> None:
    called = {"n": 0}

    def _fake_seed() -> None:
        called["n"] += 1

    monkeypatch.setattr("app.api.v1.demo.run_demo_seed", _fake_seed)

    viewer = auth_header(client, "viewer@insights.example.com")
    denied = client.post("/api/v1/demo/reset", headers=viewer)
    assert denied.status_code == 403
    assert called["n"] == 0

    admin = auth_header(client)
    ok = client.post("/api/v1/demo/reset", headers=admin)
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "ok"
    assert called["n"] == 1
