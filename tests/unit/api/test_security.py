"""Unit tests for API key authentication security dependency."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings
from app.core.security import verify_api_key


@pytest.mark.asyncio
async def test_verify_api_key_disabled() -> None:
    """When API_KEY is empty, access is allowed without credentials."""
    settings = Settings(api_key="")
    result = await verify_api_key(
        settings=settings,
        header_key=None,
        bearer_creds=None,
    )
    assert result is None


@pytest.mark.asyncio
async def test_verify_api_key_header_success() -> None:
    """Valid X-API-Key header passes verification."""
    settings = Settings(api_key="secret-key-123")
    result = await verify_api_key(
        settings=settings,
        header_key="secret-key-123",
        bearer_creds=None,
    )
    assert result == "secret-key-123"


@pytest.mark.asyncio
async def test_verify_api_key_bearer_success() -> None:
    """Valid Bearer token passes verification."""
    settings = Settings(api_key="secret-key-123")
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="secret-key-123")
    result = await verify_api_key(
        settings=settings,
        header_key=None,
        bearer_creds=creds,
    )
    assert result == "secret-key-123"


@pytest.mark.asyncio
async def test_verify_api_key_invalid_raises() -> None:
    """Invalid or missing key raises 401 Unauthorized."""
    settings = Settings(api_key="secret-key-123")
    with pytest.raises(HTTPException) as exc_info:
        await verify_api_key(
            settings=settings,
            header_key="wrong-key",
            bearer_creds=None,
        )
    assert exc_info.value.status_code == 401
