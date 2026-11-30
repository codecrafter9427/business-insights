"""Application settings loaded from environment placeholders."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_PRODUCT_ROOT = Path(__file__).resolve().parents[3]
_ENV_CANDIDATES = (
    str(Path(".env")),
    str(_PRODUCT_ROOT / ".env"),
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_CANDIDATES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Business Insights API"
    api_v1_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+psycopg://insights:insights_dev_password@localhost:5437/business_insights"
    )
    cors_origins: str = "http://localhost:3005"
    demo_auth_enabled: bool = True
    demo_secret_key: str = "insights-demo-secret-change-me"
    demo_user_email: str = "demo@insights.example.com"
    demo_user_password: str = "demo"
    demo_analyst_email: str = "analyst@insights.example.com"
    demo_analyst_password: str = "demo"
    ai_provider: str = "demo"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # M6/M7 connectors (default off — seed/CSV demos unchanged)
    connectors_enabled: bool = False
    # Placeholder only — when CONNECTORS_ENABLED=true, must be replaced (≥24 chars,
    # not a documented default). Fail-closed at startup and on encrypt.
    connector_credentials_key: str = "insights-connector-dev-key-change-me"
    connector_http_timeout_seconds: float = 5.0
    connector_base_url_allowlist: str = (
        "http://localhost:8000,http://localhost:8001,"
        "http://localhost:8002,http://localhost:8003,http://localhost:8004"
    )
    # When true, client errors omit the full allowlist (SSRF hygiene).
    connector_strict_errors: bool = True
    # Prefer https:// for non-loopback base URLs when true.
    connector_require_https_non_localhost: bool = True
    connector_prefer_synced: bool = True
    # Soft retention guidance for ConnectorSyncRun rows (days); ops note only.
    connector_sync_run_retention_days: int = 90
    inventory_connector_base_url: str = "http://localhost:8000"
    sales_crm_connector_base_url: str = "http://localhost:8002"
    field_service_connector_base_url: str = "http://localhost:8003"
    invoice_ai_connector_base_url: str = "http://localhost:8004"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def connector_allowlist(self) -> list[str]:
        return [
            o.strip().rstrip("/")
            for o in self.connector_base_url_allowlist.split(",")
            if o.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
