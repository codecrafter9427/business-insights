"""Health / readiness smoke tests."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import APP_VERSION, app


def test_health_ok() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "business-insights"
    assert body["version"] == APP_VERSION
    assert body["version"] == "0.7.0-m7"


def test_ready_ok_when_db_up(monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "connectors_enabled", False)

    mock_session = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_session
    mock_cm.__exit__.return_value = False

    with patch("app.main.SessionLocal", return_value=mock_cm):
        client = TestClient(app)
        res = client.get("/ready")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
        assert body["connectors_enabled"] is False
        assert body["connector_vault"] == "n/a"
        assert body["version"] == "0.7.0-m7"


def test_ready_503_when_db_down() -> None:
    mock_cm = MagicMock()
    mock_cm.__enter__.side_effect = OSError("db down")
    mock_cm.__exit__.return_value = False

    with patch("app.main.SessionLocal", return_value=mock_cm):
        client = TestClient(app)
        res = client.get("/ready")
        assert res.status_code == 503
        body = res.json()
        assert body["status"] == "not_ready"
        assert body["database"] == "error"


def test_ready_503_weak_vault_when_connectors_on(monkeypatch) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "connectors_enabled", True)
    monkeypatch.setattr(
        settings, "connector_credentials_key", "insights-connector-dev-key-change-me"
    )

    mock_session = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_session
    mock_cm.__exit__.return_value = False

    with patch("app.main.SessionLocal", return_value=mock_cm):
        # Lifespan would also fail — construct app request without re-running weak boot:
        # TestClient triggers lifespan; disable connectors for enter then re-enable.
        monkeypatch.setattr(settings, "connectors_enabled", False)
        client = TestClient(app)
        monkeypatch.setattr(settings, "connectors_enabled", True)
        res = client.get("/health/ready")
        assert res.status_code == 503
        body = res.json()
        assert body["status"] == "not_ready"
        assert body["connector_vault"] == "error"
        assert body["detail"] == "connector_credentials_key_insecure"
