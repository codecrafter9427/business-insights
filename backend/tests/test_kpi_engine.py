"""Unit tests — KPI engine matches deterministic seed expectations."""

from __future__ import annotations

from decimal import Decimal

from app.models import DatasetRow
from app.services.kpi_engine import compute_all_kpis, compute_kpi, compute_metric_value
from app.services.seed_math import (
    DATASET_SPECS,
    SEED_MONTHS,
    expected_kpis_for_month_index,
    expected_kpis_for_range,
    month_end,
)
from tests.conftest import ORG_A


def test_expected_month_zero_known_values() -> None:
    """Pin a few known seed values so formula drift is caught."""
    values = expected_kpis_for_month_index(0)
    # Sales channels: web 51000 + retail 47000 + partner 44500 = 142500
    assert values["revenue"] == Decimal("142500")
    assert values["expenses"] == Decimal("59100")
    assert values["gross_margin"] == Decimal("0.5733")
    assert values["receivables"] == Decimal("38000")
    assert values["inventory_value"] == Decimal("258200")
    assert values["service_completion_rate"] == Decimal("0.8302")


def test_compute_metric_value_from_rows_matches_month() -> None:
    i = 3
    period = SEED_MONTHS[i]
    sales = DATASET_SPECS[0]
    rows = [
        DatasetRow(
            period_date=period,
            dimension_key=ch,
            dimensions={"segment": ch},
            measures=sales["builder"](i, ch),
        )
        for ch in sales["channels"]
    ]
    value, count = compute_metric_value(rows, "revenue")
    assert count == 3
    assert value == expected_kpis_for_month_index(i)["revenue"]

    margin, _ = compute_metric_value(rows, "gross_margin")
    assert margin == expected_kpis_for_month_index(i)["gross_margin"]


def test_engine_matches_seed_for_single_month(db_session) -> None:
    i = 5
    start = SEED_MONTHS[i]
    end = month_end(start)
    expected = expected_kpis_for_month_index(i)
    for code, exp in expected.items():
        result = compute_kpi(db_session, ORG_A, code, start, end)
        assert result is not None, code
        assert result.value == exp, f"{code}: {result.value} != {exp}"


def test_engine_matches_seed_for_full_range(db_session) -> None:
    start = SEED_MONTHS[0]
    end = month_end(SEED_MONTHS[-1])
    expected = expected_kpis_for_range(start, end)
    results = {r.code: r.value for r in compute_all_kpis(db_session, ORG_A, start, end)}
    for code, exp in expected.items():
        assert results[code] == exp, f"{code}: {results[code]} != {exp}"


def test_metrics_api_matches_seed(client) -> None:
    from tests.conftest import auth_header

    headers = auth_header(client)
    start = SEED_MONTHS[0].isoformat()
    end = month_end(SEED_MONTHS[-1]).isoformat()
    res = client.get(
        f"/api/v1/metrics?start_date={start}&end_date={end}",
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    expected = expected_kpis_for_range(SEED_MONTHS[0], month_end(SEED_MONTHS[-1]))
    by_code = {item["code"]: Decimal(str(item["value"])) for item in body["items"]}
    for code, exp in expected.items():
        # float round-trip — compare quantized
        assert abs(by_code[code] - exp) < Decimal("0.0002"), code


def test_dashboard_default_kpis(client) -> None:
    from tests.conftest import auth_header

    headers = auth_header(client)
    start = SEED_MONTHS[0].isoformat()
    end = month_end(SEED_MONTHS[-1]).isoformat()
    res = client.get(
        f"/api/v1/dashboards/default?start_date={start}&end_date={end}",
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Executive Overview"
    kpi_widgets = [w for w in body["widgets"] if w["widget_type"] == "kpi"]
    assert len(kpi_widgets) == 6
    assert any(w["widget_type"] == "trend" for w in body["widgets"])
    expected = expected_kpis_for_range(SEED_MONTHS[0], month_end(SEED_MONTHS[-1]))
    for w in kpi_widgets:
        code = w["metric_code"]
        assert abs(Decimal(str(w["value"])) - expected[code]) < Decimal("0.0002")
        assert w["formula"]
        assert w["source_fields"]
