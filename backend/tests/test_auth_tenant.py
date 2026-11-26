"""Auth + organization tenant isolation smoke tests."""

from __future__ import annotations

from tests.conftest import DATASET_A, DATASET_B


def test_demo_login_admin(client) -> None:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "demo@insights.example.com", "password": "demo"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "admin"
    assert body["user"]["email"] == "demo@insights.example.com"
    assert body["user"]["organization_id"]


def test_demo_login_analyst_role(client) -> None:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "analyst@insights.example.com", "password": "demo"},
    )
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "analyst"


def test_demo_login_invalid_credentials(client) -> None:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "demo@insights.example.com", "password": "wrong"},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_credentials"


def test_me_requires_auth(client) -> None:
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401


def test_me_with_token(client) -> None:
    login = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "demo@insights.example.com", "password": "demo"},
    )
    token = login.json()["access_token"]
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "admin"


def test_datasets_scoped_to_org(client) -> None:
    login = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "demo@insights.example.com", "password": "demo"},
    )
    token = login.json()["access_token"]
    res = client.get(
        "/api/v1/datasets",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 5
    names = {item["name"] for item in body["items"]}
    assert "Sales Orders" in names
    assert any(item["id"] == str(DATASET_A) for item in body["items"])
    # Foreign tenant dataset must not leak
    assert all(item["id"] != str(DATASET_B) for item in body["items"])


def test_cannot_read_other_org_dataset(client) -> None:
    login = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "demo@insights.example.com", "password": "demo"},
    )
    token = login.json()["access_token"]
    res = client.get(
        f"/api/v1/datasets/{DATASET_B}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_other_org_can_read_own_dataset(client) -> None:
    login = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "admin@acme-sandbox.example.com", "password": "demo"},
    )
    token = login.json()["access_token"]
    res = client.get(
        f"/api/v1/datasets/{DATASET_B}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    assert res.json()["name"] == "Acme Private Sales"
