"""CSV parse, column mapping, validation, and import helpers."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any


REQUIRED_LOGICAL_FIELDS = ("period_date", "dimension_key")


def parse_csv_text(raw: str) -> tuple[list[str], list[dict[str, str]]]:
    """Parse CSV into headers + row dicts (all values as strings)."""
    text = raw.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row")
    headers = [h.strip() for h in reader.fieldnames if h and h.strip()]
    rows: list[dict[str, str]] = []
    for row in reader:
        cleaned = {
            (k.strip() if k else k): (v.strip() if isinstance(v, str) else v)
            for k, v in row.items()
            if k and k.strip()
        }
        if any(cleaned.values()):
            rows.append(cleaned)
    return headers, rows


def suggest_column_map(headers: list[str], schema_fields: list[str]) -> dict[str, str]:
    """Best-effort mapping from CSV headers → logical fields."""
    aliases = {
        "period": "period_date",
        "period_date": "period_date",
        "date": "period_date",
        "month": "period_date",
        "channel": "dimension_key",
        "category": "dimension_key",
        "warehouse": "dimension_key",
        "region": "dimension_key",
        "bucket": "dimension_key",
        "segment": "dimension_key",
        "dimension": "dimension_key",
        "dimension_key": "dimension_key",
    }
    mapping: dict[str, str] = {}
    schema_lower = {f.lower(): f for f in schema_fields}

    for header in headers:
        key = header.lower().replace(" ", "_")
        if key in aliases:
            mapping[aliases[key]] = header
        elif key in schema_lower:
            mapping[schema_lower[key]] = header
        elif key not in {"period_date", "dimension_key"}:
            mapping[key] = header

    return mapping


def _parse_period(value: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y-%m"):
        try:
            dt = datetime.strptime(value, fmt)
            if fmt == "%Y-%m":
                return date(dt.year, dt.month, 1)
            return dt.date()
        except ValueError:
            continue
    raise ValueError(f"Invalid period date: {value}")


def _parse_number(value: str) -> float:
    cleaned = value.replace(",", "").strip()
    if cleaned == "":
        raise ValueError("Empty numeric value")
    return float(cleaned)


def validate_mapped_rows(
    rows: list[dict[str, str]],
    column_map: dict[str, str],
    measure_fields: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Apply column_map and validate.

    column_map: logical_field → csv_header
    Returns (valid_rows, invalid_rows).
    """
    period_col = column_map.get("period_date")
    dim_col = column_map.get("dimension_key")
    if not period_col:
        raise ValueError("column_map must include period_date")

    valid: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []

    for idx, raw in enumerate(rows, start=2):  # header is line 1
        errors: list[str] = []
        try:
            period = _parse_period(raw.get(period_col, ""))
        except (ValueError, TypeError) as exc:
            errors.append(str(exc))
            period = None

        dimension_key = (raw.get(dim_col, "") if dim_col else "") or ""
        if dim_col and not dimension_key:
            errors.append("dimension_key is empty")

        measures: dict[str, Any] = {}
        for field in measure_fields:
            header = column_map.get(field)
            if not header:
                continue
            raw_val = raw.get(header, "")
            if raw_val == "" or raw_val is None:
                errors.append(f"Missing measure: {field}")
                continue
            try:
                measures[field] = _parse_number(str(raw_val))
            except ValueError:
                errors.append(f"Invalid number for {field}: {raw_val}")

        if not measures and not errors:
            errors.append("No measure columns mapped")

        if errors:
            invalid.append({"row_number": idx, "raw": raw, "errors": errors})
            continue

        assert period is not None
        valid.append(
            {
                "period_date": period.isoformat(),
                "dimension_key": dimension_key,
                "dimensions": {"segment": dimension_key} if dimension_key else {},
                "measures": measures,
            }
        )

    return valid, invalid


def measure_fields_from_schema(schema_fields: list[str]) -> list[str]:
    skip = {
        "period",
        "period_date",
        "channel",
        "category",
        "warehouse",
        "region",
        "bucket",
        "segment",
        "dimension",
        "dimension_key",
    }
    return [f for f in schema_fields if f.lower() not in skip]


def rows_to_csv(headers: list[str], rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()
