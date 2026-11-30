"""Outbound HTTP client for insights-connector/v1 with allowlist + timeouts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings

INSIGHTS_CONNECTOR_PREFIX = "/api/v1/connectors/insights/v1"
ACCEPT_HEADER = "application/vnd.portfolio.insights-connector.v1+json"

_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "[::1]"})


class ConnectorHttpError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


@dataclass(frozen=True)
class ConnectorHttpResult:
    path: str
    status_code: int
    body: dict[str, Any] | None
    partial: bool = False


def normalize_base_url(base_url: str) -> str:
    return base_url.strip().rstrip("/")


def _is_loopback(netloc: str) -> bool:
    host = netloc.split("@")[-1]
    if host.startswith("["):
        # IPv6 literal with optional port: [::1]:8000
        host = host.split("]")[0] + "]"
        return host.lower() in _LOOPBACK_HOSTS or host.lower() == "[::1]"
    host_only = host.split(":")[0].lower()
    return host_only in _LOOPBACK_HOSTS


def assert_base_url_allowed(base_url: str) -> str:
    settings = get_settings()
    normalized = normalize_base_url(base_url)
    allowlist = settings.connector_allowlist
    if normalized not in allowlist:
        details: dict[str, Any] | None = None
        if not settings.connector_strict_errors:
            details = {"allowlist": allowlist}
        raise ConnectorHttpError(
            "base_url_not_allowed",
            "Base URL not in CONNECTOR_BASE_URL_ALLOWLIST",
            details=details,
        )
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConnectorHttpError("invalid_base_url", "Invalid connector base URL")
    if parsed.username or parsed.password:
        raise ConnectorHttpError("invalid_base_url", "Credentials in URL are not allowed")
    if (
        settings.connector_require_https_non_localhost
        and not _is_loopback(parsed.netloc)
        and parsed.scheme != "https"
    ):
        raise ConnectorHttpError(
            "https_required",
            "Non-localhost connector base URLs must use https://",
        )
    return normalized


def _headers(token: str | None, external_org_hint: str | None) -> dict[str, str]:
    headers = {
        "Accept": ACCEPT_HEADER,
        "User-Agent": "business-insights-connectors/0.7.0-m7",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if external_org_hint:
        headers["X-Organization-Id"] = external_org_hint
    return headers


def get_json(
    base_url: str,
    relative_path: str,
    *,
    token: str | None,
    external_org_hint: str | None = None,
    client: httpx.Client | None = None,
) -> ConnectorHttpResult:
    """GET a path under the insights-connector/v1 prefix."""
    settings = get_settings()
    root = assert_base_url_allowed(base_url)
    rel = relative_path.lstrip("/")
    url = f"{root}{INSIGHTS_CONNECTOR_PREFIX}/{rel}"
    timeout = settings.connector_http_timeout_seconds
    owns_client = client is None
    http = client or httpx.Client(
        timeout=timeout,
        follow_redirects=False,
    )
    try:
        try:
            response = http.get(url, headers=_headers(token, external_org_hint))
        except httpx.TimeoutException as exc:
            raise ConnectorHttpError(
                "unavailable",
                f"Timed out calling {rel}",
                details={"path": rel},
            ) from exc
        except httpx.HTTPError as exc:
            raise ConnectorHttpError(
                "unavailable",
                f"Sibling unavailable for {rel}: {exc.__class__.__name__}",
                details={"path": rel},
            ) from exc

        body: dict[str, Any] | None = None
        if response.content:
            try:
                parsed = response.json()
                body = parsed if isinstance(parsed, dict) else {"data": parsed}
            except ValueError:
                body = None

        if response.status_code >= 400:
            raise ConnectorHttpError(
                "http_error",
                f"Sibling returned HTTP {response.status_code} for {rel}",
                status_code=response.status_code,
                details={"path": rel, "status": response.status_code},
            )

        partial = bool(body.get("partial")) if body else False
        return ConnectorHttpResult(
            path=rel,
            status_code=response.status_code,
            body=body,
            partial=partial,
        )
    finally:
        if owns_client:
            http.close()


def probe_health(
    base_url: str,
    *,
    token: str | None,
    external_org_hint: str | None = None,
    client: httpx.Client | None = None,
) -> ConnectorHttpResult:
    return get_json(
        base_url,
        "health",
        token=token,
        external_org_hint=external_org_hint,
        client=client,
    )


def fetch_summary(
    base_url: str,
    summary_paths: list[str],
    *,
    token: str | None,
    external_org_hint: str | None = None,
    client: httpx.Client | None = None,
) -> tuple[ConnectorHttpResult, list[dict[str, Any]]]:
    """Try product-specific summary paths in order; collect attempts for audit."""
    attempts: list[dict[str, Any]] = []
    last_error: ConnectorHttpError | None = None
    for path in summary_paths:
        try:
            result = get_json(
                base_url,
                path,
                token=token,
                external_org_hint=external_org_hint,
                client=client,
            )
            attempts.append({"path": path, "status": result.status_code, "ok": True})
            return result, attempts
        except ConnectorHttpError as exc:
            last_error = exc
            attempts.append(
                {
                    "path": path,
                    "status": exc.status_code,
                    "ok": False,
                    "code": exc.code,
                    "message": exc.message,
                }
            )
            # 404 → try next fallback path; other errors still try fallbacks
            continue
    if last_error is not None:
        raise last_error
    raise ConnectorHttpError("unavailable", "No summary paths configured")
