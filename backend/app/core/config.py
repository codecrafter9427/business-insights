"""Application settings loaded from environment placeholders."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Business Insights API"
    api_v1_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+psycopg://insights:insights_dev_password@localhost:5436/business_insights"
    )
    cors_origins: str = "http://localhost:3005"
    demo_auth_enabled: bool = True
    demo_user_email: str = "demo@insights.example.com"
    demo_user_password: str = "demo"
    ai_provider: str = "demo"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
