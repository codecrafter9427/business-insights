"""Known sibling products and Insights metric mapping."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.models import ConnectorProductKey

# Relative paths under /api/v1/connectors/insights/v1/
# Invoice may expose payables/summary instead of (or in addition to) summary.
PRODUCT_CATALOG: dict[str, dict[str, Any]] = {
    ConnectorProductKey.INVENTORY_AI.value: {
        "display_name": "Inventory AI",
        "summary_paths": ["summary"],
        "metric_codes": ["inventory_value"],
        "dataset_name": "Connector · Inventory Valuation",
        "seed_dataset": "Inventory Valuation",
    },
    ConnectorProductKey.SALES_CRM.value: {
        "display_name": "Sales CRM",
        "summary_paths": ["summary", "pipeline-by-stage"],
        "metric_codes": ["revenue"],
        "dataset_name": "Connector · Sales Orders",
        "seed_dataset": "Sales Orders",
    },
    ConnectorProductKey.FIELD_SERVICE.value: {
        "display_name": "Field Service",
        "summary_paths": ["summary"],
        "metric_codes": ["service_completion_rate"],
        "dataset_name": "Connector · Service Jobs",
        "seed_dataset": "Service Jobs",
    },
    ConnectorProductKey.INVOICE_AI.value: {
        "display_name": "Invoice AI",
        "summary_paths": [
            "payables/summary",
            "summary",
            "payables/aging",
            "payables/supplier-spend",
        ],
        "metric_codes": ["expenses", "receivables"],
        "dataset_name": "Connector · Invoices AR/AP",
        "expenses_dataset": "Connector · Operating Expenses",
        "seed_dataset": "Invoices AR/AP",
        "expenses_seed": "Operating Expenses",
    },
}

# Metric code → connector dataset name (when synced data is preferred)
CONNECTOR_DATASET_FOR_METRIC: dict[str, str] = {
    "inventory_value": "Connector · Inventory Valuation",
    "revenue": "Connector · Sales Orders",
    "service_completion_rate": "Connector · Service Jobs",
    "receivables": "Connector · Invoices AR/AP",
    "expenses": "Connector · Operating Expenses",
}


def product_display_name(product_key: str) -> str:
    meta = PRODUCT_CATALOG.get(product_key)
    return meta["display_name"] if meta else product_key


def default_base_url(product_key: str) -> str:
    settings = get_settings()
    mapping = {
        ConnectorProductKey.INVENTORY_AI.value: settings.inventory_connector_base_url,
        ConnectorProductKey.SALES_CRM.value: settings.sales_crm_connector_base_url,
        ConnectorProductKey.FIELD_SERVICE.value: settings.field_service_connector_base_url,
        ConnectorProductKey.INVOICE_AI.value: settings.invoice_ai_connector_base_url,
    }
    return mapping.get(product_key, "http://localhost:8000").rstrip("/")
