"""CSV import wizard + role / org-scope API tests."""

from __future__ import annotations

from tests.conftest import DATASET_A, DATASET_B, auth_header

SAMPLE_CSV = """period,channel,revenue,units,cogs
2026-11-01,web,55000,400,22000
2026-11-01,retail,48000,350,19000
bad-date,web,100,1,50
"""


def test_viewer_cannot_upload(client) -> None:
    headers = auth_header(client, "viewer@insights.example.com")
    res = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"dataset_id": str(DATASET_A)},
        files={"file": ("sales.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"


def test_import_wizard_preview_reports_invalid_rows(client) -> None:
    headers = auth_header(client, "analyst@insights.example.com")
    upload = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"dataset_id": str(DATASET_A)},
        files={"file": ("sales.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
    )
    assert upload.status_code == 201, upload.text
    job = upload.json()
    job_id = job["id"]
    assert job["headers"]
    assert "period_date" in job["suggested_map"]

    # Explicit mapping
    mapping = client.put(
        f"/api/v1/imports/{job_id}/mapping",
        headers=headers,
        json={
            "column_map": {
                "period_date": "period",
                "dimension_key": "channel",
                "revenue": "revenue",
                "units": "units",
                "cogs": "cogs",
            }
        },
    )
    assert mapping.status_code == 200

    preview = client.post(f"/api/v1/imports/{job_id}/preview", headers=headers)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["valid_count"] == 2
    assert body["invalid_count"] == 1
    assert body["invalid_rows"][0]["row_number"] == 4

    commit = client.post(f"/api/v1/imports/{job_id}/commit", headers=headers)
    assert commit.status_code == 200, commit.text
    summary = commit.json()["summary"]
    assert summary["rows_imported"] == 2
    assert summary["invalid_rows"] == 1


def test_cannot_upload_to_other_org_dataset(client) -> None:
    headers = auth_header(client)
    res = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"dataset_id": str(DATASET_B)},
        files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")},
    )
    assert res.status_code == 404


def test_metric_definitions_expose_formula_caveats(client) -> None:
    headers = auth_header(client)
    res = client.get("/api/v1/metric-definitions", headers=headers)
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 6
    revenue = next(i for i in items if i["code"] == "revenue")
    assert revenue["formula"]
    assert revenue["source_fields"]
    assert revenue["caveats"]


def test_drill_returns_underlying_rows(client) -> None:
    headers = auth_header(client)
    res = client.get(
        "/api/v1/metrics/revenue/drill?start_date=2025-11-01&end_date=2025-11-30",
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3  # web, retail, partner for Nov 2025
    assert body["dataset_name"] == "Sales Orders"


def test_dataset_csv_export(client) -> None:
    headers = auth_header(client)
    res = client.get(f"/api/v1/datasets/{DATASET_A}/export.csv", headers=headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    text = res.text
    assert "period_date" in text
    assert "revenue" in text


def test_metrics_csv_export(client) -> None:
    headers = auth_header(client)
    res = client.get("/api/v1/metrics/export.csv", headers=headers)
    assert res.status_code == 200
    assert "revenue" in res.text


def test_viewer_can_read_dashboard(client) -> None:
    headers = auth_header(client, "viewer@insights.example.com")
    res = client.get("/api/v1/dashboards/default", headers=headers)
    assert res.status_code == 200
    widgets = res.json()["widgets"]
    assert len(widgets) >= 6
    assert sum(1 for w in widgets if w["widget_type"] == "kpi") == 6
