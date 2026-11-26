"""FastAPI entrypoint — Business Insights Milestone 3."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import http_exception_handler
from app.schemas.common import HealthResponse

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.3.0-m3",
    description=(
        "Business Insights API — Milestone 3 (ask-metrics, weekly summary, "
        "Metric Story via DemoAIProvider + optional Ollama). No paid APIs."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(HTTPException, http_exception_handler)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    return HealthResponse(version="0.3.0-m3")


app.include_router(api_router, prefix=settings.api_v1_prefix)
