"""Security and authentication dependencies for API endpoints."""

from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
http_bearer = HTTPBearer(auto_error=False)


def _extract_provided_token(
    header_key: str | None,
    bearer_creds: HTTPAuthorizationCredentials | None,
) -> str | None:
    """Extract and trim API key token from headers or bearer credentials."""
    if header_key:
        return header_key.strip()
    if bearer_creds and bearer_creds.credentials:
        return bearer_creds.credentials.strip()
    return None


async def verify_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    header_key: Annotated[str | None, Security(api_key_header)] = None,
    bearer_creds: Annotated[HTTPAuthorizationCredentials | None, Security(http_bearer)] = None,
) -> str | None:
    """
    Verify API Key against application settings.

    In development mode, unconfigured API keys permit local development.
    In staging/production environments, a configured key is required.
    Token matches are compared using constant-time comparison to prevent timing attacks.
    """
    configured_key = settings.api_key.strip()
    if not configured_key:
        if settings.app_env == "development":
            return None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API authentication required in non-development environment.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    provided_token = _extract_provided_token(header_key, bearer_creds)
    if not provided_token or not secrets.compare_digest(provided_token, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return provided_token

