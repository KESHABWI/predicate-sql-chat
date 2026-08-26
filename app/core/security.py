"""Security and authentication dependencies for API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
http_bearer = HTTPBearer(auto_error=False)


async def verify_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    header_key: str | None = Security(api_key_header),
    bearer_creds: HTTPAuthorizationCredentials | None = Security(http_bearer),
) -> str | None:
    """
    Verify API Key if configured in Settings.

    If `settings.api_key` is not configured (empty), allows access (development mode).
    If `settings.api_key` is set, verifies that either X-API-Key header or Bearer token matches.
    """
    configured_key = settings.api_key.strip()
    if not configured_key:
        # Authentication is optional when no API key is configured in the environment
        return None

    provided_token = header_key or (bearer_creds.credentials if bearer_creds else None)
    if not provided_token or provided_token != configured_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return provided_token
