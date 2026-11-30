"""M6 connector consumer tests — mock HTTP; never call real siblings."""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.models import (
    AuditEvent,
    ConnectorConnection,
    ConnectorCredential,
    ConnectorStatus,
    DataSource,
    Dataset,
    DatasetRow,
)
from app.services.connectors.client import INSIGHTS_CONNECTOR_PREFIX
from app.services.credential_vault import decrypt_secret
from tests.conftest import ORG_A, ORG_B, auth_header


# Strong vault key for connector-on tests (not a documented placeholder).
_TEST_VAULT_KEY = "test-insights-connector-vault-key-m7-safe"


@pytest.fixture()
def enable_connectors(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "connectors_enabled", True)
    monkeypatch.setattr(settings, "connector_prefer_synced", True)
    monkeypatch.setattr(settings, "connector_credentials_key", _TEST_VAULT_KEY)
    monkeypatch.setattr(settings, "connector_strict_errors", True)
    monkeypatch.setattr(settings, "connector_require_https_non_localhost", True)
    monkeypatch.setattr(
        settings,
        "connector_base_url_allowlist",
        "http://localhost:8000,http://localhost:8001,http://localhost:8002,"
        "http://localhost:8003,http://localhost:8004,"
        "https://sibling.example.com:8443,http://sibling.example.com:8080",
    )
    yield settings


def _mock_transport(
    *,
    health: dict[str, Any] | None = None,
    summary: dict[str, Any] | None = None,
    summary_status: int = 200,
    health_status: int = 200,
    fail_connect: bool = False,
    path_map: dict[str, tuple[int, dict[str, Any]]] | None = None,
) -> httpx.MockTransport:
    routes = path_map or {}

    def handler(request: httpx.Request) -> httpx.Response:
        if fail_connect:
            raise httpx.ConnectError("simulated down", request=request)
        path = request.url.path
        # Strip prefix for matching
        rel = path
        if INSIGHTS_CONNECTOR_PREFIX in path:
            rel = path.split(INSIGHTS_CONNECTOR_PREFIX, 1)[1].lstrip("/")

        if rel in routes:
            status, body = routes[rel]
            return httpx.Response(status, json=body)

        if rel == "health" or path.endswith("/health"):
            body = health or {
                "status": "ok",
                "product": "inventory_ai",
                "api_version": "insights-connector/v1",
                "organization_id": str(uuid.uuid4()),
                "generated_at": "2026-10-31T12:00:00Z",
            }
            return httpx.Response(health_status, json=body)

        if rel in {"summary", "payables/summary"} or path.endswith("/summary"):
            body = summary or {"inventory_value": 12345.67, "partial": False}
            return httpx.Response(summary_status, json=body)

        return httpx.Response(404, json={"error": {"code": "not_found", "message": rel}})

    return httpx.MockTransport(handler)


@pytest.fixture()
def patch_http(monkeypatch: pytest.MonkeyPatch):
    """Replace httpx.Client used by connector client with a controllable mock."""

    state: dict[str, Any] = {
        "transport": _mock_transport(),
    }

    class PatchedClient(httpx.Client):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            kwargs = dict(kwargs)
            kwargs["transport"] = state["transport"]
            kwargs.setdefault("follow_redirects", False)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(
        "app.services.connectors.client.httpx.Client",
        PatchedClient,
    )
    return state


def _create_connected(
    client: TestClient,
    *,
    product_key: str = "inventory_ai",
    base_url: str = "http://localhost:8000",
    token: str = "sibling-secret-token-abc",
) -> dict[str, Any]:
    headers = auth_header(client)
    created = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"product_key": product_key, "base_url": base_url},
    )
    assert created.status_code == 201, created.text
    conn = created.json()
    connected = client.post(
        f"/api/v1/connectors/{conn['id']}/connect",
        headers=headers,
        json={"api_token": token},
    )
    assert connected.status_code == 200, connected.text
    return connected.json()


def test_list_disabled_by_default(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "connectors_enabled", False)
    headers = auth_header(client)
    res = client.get("/api/v1/connectors", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["enabled"] is False
    assert body["items"] == []
    assert len(body["catalog"]) == 4


def test_create_connect_sync_happy_path(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport(
        summary={"inventory_value": 99001.5, "sku_count": 12}
    )
    conn = _create_connected(client)
    assert conn["has_credential"] is True
    assert conn["token_hint"] and conn["token_hint"].endswith("abc")
    raw = json.dumps(conn)
    assert "sibling-secret-token-abc" not in raw
    assert "ciphertext" not in raw

    # Credential encrypted in DB
    cred = db_session.scalar(select(ConnectorCredential))
    assert cred is not None
    assert decrypt_secret(cred.ciphertext) == "sibling-secret-token-abc"

    headers = auth_header(client)
    sync = client.post(f"/api/v1/connectors/{conn['id']}/sync", headers=headers)
    assert sync.status_code == 200, sync.text
    run = sync.json()
    assert run["status"] in {"succeeded", "partial"}
    assert run["rows_written"] >= 1
    assert "sibling-secret" not in json.dumps(run)

    ds = db_session.scalar(
        select(Dataset).where(Dataset.name == "Connector · Inventory Valuation")
    )
    assert ds is not None
    rows = db_session.scalars(
        select(DatasetRow).where(DatasetRow.dataset_id == ds.id)
    ).all()
    assert len(rows) == 1
    assert rows[0].measures["on_hand_value"] == 99001.5
    assert rows[0].dimensions["source_product"] == "inventory_ai"
    assert "last_synced_at" in rows[0].dimensions

    audits = db_session.scalars(
        select(AuditEvent).where(AuditEvent.action.in_(["connector.connect", "connector.sync"]))
    ).all()
    assert len(audits) >= 2
    for a in audits:
        assert "sibling-secret" not in json.dumps(a.details)


def test_sync_unavailable_graceful(
    client: TestClient,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport(fail_connect=True)
    # Connect may fail health — still store creds with error status
    headers = auth_header(client)
    created = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"product_key": "sales_crm", "base_url": "http://localhost:8002"},
    )
    assert created.status_code == 201
    conn_id = created.json()["id"]
    connected = client.post(
        f"/api/v1/connectors/{conn_id}/connect",
        headers=headers,
        json={"api_token": "tok"},
    )
    assert connected.status_code == 200
    assert connected.json()["status"] in {
        ConnectorStatus.ERROR.value,
        ConnectorStatus.DEGRADED.value,
        ConnectorStatus.CONNECTED.value,
    }

    sync = client.post(f"/api/v1/connectors/{conn_id}/sync", headers=headers)
    assert sync.status_code == 200
    body = sync.json()
    assert body["status"] == "failed"
    assert body["rows_written"] == 0


def test_invoice_payables_summary_fallback(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    """Invoice may expose payables/summary instead of summary."""
    patch_http["transport"] = _mock_transport(
        path_map={
            "health": (
                200,
                {
                    "status": "ok",
                    "product": "invoice_ai",
                    "api_version": "insights-connector/v1",
                },
            ),
            "summary": (404, {"error": {"code": "not_found", "message": "no"}}),
            "payables/summary": (
                200,
                {
                    "outstanding_balance": "4200.00",
                    "paid_this_month": {
                        "year_month": "2026-10",
                        "amount_paid": "1800.00",
                    },
                    "aging_totals": {"current": "2000", "1_30": "2200"},
                },
            ),
        }
    )
    conn = _create_connected(
        client,
        product_key="invoice_ai",
        base_url="http://localhost:8004",
    )
    headers = auth_header(client)
    sync = client.post(f"/api/v1/connectors/{conn['id']}/sync", headers=headers)
    assert sync.status_code == 200, sync.text
    run = sync.json()
    assert run["rows_written"] >= 1
    assert "expenses" in (run["summary"].get("metrics_found") or []) or run[
        "rows_written"
    ] >= 1

    exp = db_session.scalar(
        select(Dataset).where(Dataset.name == "Connector · Operating Expenses")
    )
    assert exp is not None


def test_viewer_cannot_connect_or_sync(
    client: TestClient,
    enable_connectors,
    patch_http,
) -> None:
    admin = auth_header(client)
    created = client.post(
        "/api/v1/connectors",
        headers=admin,
        json={"product_key": "field_service", "base_url": "http://localhost:8003"},
    )
    assert created.status_code == 201
    conn_id = created.json()["id"]

    viewer = auth_header(client, "viewer@insights.example.com")
    denied = client.post(
        f"/api/v1/connectors/{conn_id}/connect",
        headers=viewer,
        json={"api_token": "x"},
    )
    assert denied.status_code == 403

    # Admin connects for sync denial check
    patch_http["transport"] = _mock_transport(
        summary={"completion_rate": 0.91},
        health={"status": "ok", "product": "field_service", "api_version": "v1"},
    )
    client.post(
        f"/api/v1/connectors/{conn_id}/connect",
        headers=admin,
        json={"api_token": "field-token"},
    )
    sync_denied = client.post(
        f"/api/v1/connectors/{conn_id}/sync",
        headers=viewer,
    )
    assert sync_denied.status_code == 403


def test_analyst_can_sync_not_connect(
    client: TestClient,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport(
        summary={"won_total": 55000},
        health={"status": "ok", "product": "sales_crm", "api_version": "v1"},
    )
    conn = _create_connected(
        client, product_key="sales_crm", base_url="http://localhost:8002"
    )
    analyst = auth_header(client, "analyst@insights.example.com")
    connect_denied = client.post(
        f"/api/v1/connectors/{conn['id']}/connect",
        headers=analyst,
        json={"api_token": "nope"},
    )
    assert connect_denied.status_code == 403

    sync = client.post(
        f"/api/v1/connectors/{conn['id']}/sync",
        headers=analyst,
    )
    assert sync.status_code == 200, sync.text


def test_org_isolation(
    client: TestClient,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport()
    conn = _create_connected(client)
    other = auth_header(client, "admin@acme-sandbox.example.com")
    res = client.get(f"/api/v1/connectors/{conn['id']}", headers=other)
    assert res.status_code == 404
    sync = client.post(f"/api/v1/connectors/{conn['id']}/sync", headers=other)
    assert sync.status_code == 404


def test_reject_non_allowlisted_base_url(
    client: TestClient,
    enable_connectors,
) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={
            "product_key": "inventory_ai",
            "base_url": "http://evil.example.com:9999",
        },
    )
    assert res.status_code == 400
    body = res.json()
    assert body["error"]["code"] == "base_url_not_allowed"
    # Strict errors: do not leak full allowlist
    assert "allowlist" not in (body["error"].get("details") or {})
    assert "localhost:8000" not in res.text


def test_reject_http_non_localhost_when_https_required(
    client: TestClient,
    enable_connectors,
) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={
            "product_key": "inventory_ai",
            "base_url": "http://sibling.example.com:8080",
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "https_required"


def test_fail_closed_weak_credentials_key(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "connectors_enabled", True)
    monkeypatch.setattr(
        settings, "connector_credentials_key", "insights-connector-dev-key-change-me"
    )
    headers = auth_header(client)
    res = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"product_key": "inventory_ai", "base_url": "http://localhost:8000"},
    )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "connector_credentials_key_insecure"


def test_fail_closed_short_credentials_key(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "connectors_enabled", True)
    monkeypatch.setattr(settings, "connector_credentials_key", "too-short-key")
    headers = auth_header(client)
    res = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"product_key": "sales_crm", "base_url": "http://localhost:8002"},
    )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "connector_credentials_key_too_short"


def test_secret_never_in_list_response(
    client: TestClient,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport()
    _create_connected(client, token="super-secret-value-xyz")
    headers = auth_header(client)
    listed = client.get("/api/v1/connectors", headers=headers)
    assert listed.status_code == 200
    payload = listed.text
    assert "super-secret-value-xyz" not in payload
    assert "ciphertext" not in payload
    item = listed.json()["items"][0]
    assert item["has_credential"] is True
    assert item.get("api_token") is None


def test_mutations_blocked_when_disabled(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "connectors_enabled", False)
    headers = auth_header(client)
    res = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"product_key": "inventory_ai"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "connectors_disabled"


def test_disconnect_clears_credential(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    patch_http["transport"] = _mock_transport()
    conn = _create_connected(client)
    headers = auth_header(client)
    res = client.post(
        f"/api/v1/connectors/{conn['id']}/disconnect",
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["status"] == "disconnected"
    assert res.json()["has_credential"] is False
    cred = db_session.scalar(
        select(ConnectorCredential).where(
            ConnectorCredential.connection_id == uuid.UUID(conn["id"])
        )
    )
    assert cred is None


def test_health_version_m7() -> None:
    from app.main import app

    with TestClient(app) as c:
        res = c.get("/health")
        assert res.status_code == 200
        assert res.json()["version"] == "0.7.0-m7"


def test_kpi_prefers_synced_connector_rows(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    """After mock sync, KPI value + caveats cite connector source_product."""
    from datetime import date
    from decimal import Decimal

    from app.services.kpi_engine import compute_kpi
    from app.services.seed_math import month_end
    from tests.conftest import ORG_A

    patch_http["transport"] = _mock_transport(
        summary={
            "inventory_value": 12345.67,
            "sku_count": 9,
            "period": {"end": "2026-10-31"},
        }
    )
    conn = _create_connected(client)
    headers = auth_header(client)
    sync = client.post(f"/api/v1/connectors/{conn['id']}/sync", headers=headers)
    assert sync.status_code == 200, sync.text
    assert sync.json()["status"] in {"succeeded", "partial"}

    start = date(2026, 10, 1)
    end = month_end(start)
    result = compute_kpi(db_session, ORG_A, "inventory_value", start, end)
    assert result is not None
    assert result.value == Decimal("12345.67")
    assert result.caveats is not None
    assert "Source: inventory_ai" in result.caveats
    assert "last_synced_at=" in result.caveats

    api = client.get(
        "/api/v1/metrics",
        headers=headers,
        params={
            "codes": "inventory_value",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    )
    assert api.status_code == 200, api.text
    items = api.json()["items"]
    assert len(items) == 1
    assert float(items[0]["value"]) == 12345.67
    assert "inventory_ai" in (items[0].get("caveats") or "")


def test_kpi_falls_back_to_seed_when_sync_failed(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    """Failed sync must not invent figures — seed/CSV KPIs still compute."""
    from decimal import Decimal

    from app.services.kpi_engine import compute_kpi
    from app.services.seed_math import (
        SEED_MONTHS,
        expected_kpis_for_month_index,
        month_end,
    )
    from tests.conftest import ORG_A

    patch_http["transport"] = _mock_transport(fail_connect=True)
    conn = _create_connected(client)
    headers = auth_header(client)
    sync = client.post(f"/api/v1/connectors/{conn['id']}/sync", headers=headers)
    assert sync.status_code == 200
    assert sync.json()["status"] == "failed"

    # No connector dataset rows → engine falls back to seed Inventory Valuation
    period = SEED_MONTHS[-1]
    expected = expected_kpis_for_month_index(len(SEED_MONTHS) - 1)["inventory_value"]
    result = compute_kpi(
        db_session, ORG_A, "inventory_value", period, month_end(period)
    )
    assert result is not None
    assert result.value == expected
    assert "Source: inventory_ai" not in (result.caveats or "")


def test_kpi_falls_back_to_seed_when_connector_dataset_empty(
    client: TestClient,
    db_session,
    enable_connectors,
    patch_http,
) -> None:
    """Connectors on + prefer synced, but no sync yet → seed values."""
    from app.services.kpi_engine import compute_kpi
    from app.services.seed_math import (
        SEED_MONTHS,
        expected_kpis_for_month_index,
        month_end,
    )
    from tests.conftest import ORG_A

    # Enable flag only — never sync
    patch_http["transport"] = _mock_transport()
    period = SEED_MONTHS[-1]
    expected = expected_kpis_for_month_index(len(SEED_MONTHS) - 1)["inventory_value"]
    result = compute_kpi(
        db_session, ORG_A, "inventory_value", period, month_end(period)
    )
    assert result is not None
    assert result.value == expected
