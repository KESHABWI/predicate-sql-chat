"""Unit tests for the LLM Provider fallback chain."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import NoValidProviderError, ProviderUnavailableError
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.llm.fallback_chain import FallbackChain


@pytest.mark.asyncio
async def test_fallback_chain_first_success() -> None:
    """Test fallback chain returns immediately when first provider succeeds."""
    mock_provider_1 = MagicMock(spec=LLMProvider)
    mock_provider_1.chat = AsyncMock(return_value="Answer from Provider 1")

    mock_provider_2 = MagicMock(spec=LLMProvider)
    mock_provider_2.chat = AsyncMock()

    chain = FallbackChain([mock_provider_1, mock_provider_2])
    answer = await chain.chat("test")

    assert answer == "Answer from Provider 1"
    mock_provider_1.chat.assert_called_once_with(question="test")
    mock_provider_2.chat.assert_not_called()


@pytest.mark.asyncio
async def test_fallback_chain_fallback_success() -> None:
    """Test fallback chain tries next provider on ProviderUnavailableError."""
    mock_provider_1 = MagicMock(spec=LLMProvider)
    mock_provider_1.chat = AsyncMock(side_effect=ProviderUnavailableError("provider1"))

    mock_provider_2 = MagicMock(spec=LLMProvider)
    mock_provider_2.chat = AsyncMock(return_value="Answer from Provider 2")

    chain = FallbackChain([mock_provider_1, mock_provider_2])
    answer = await chain.chat("test")

    assert answer == "Answer from Provider 2"
    mock_provider_1.chat.assert_called_once_with(question="test")
    mock_provider_2.chat.assert_called_once_with(question="test")


@pytest.mark.asyncio
async def test_fallback_chain_all_fail() -> None:
    """Test NoValidProviderError is raised when all providers fail."""
    mock_provider_1 = MagicMock(spec=LLMProvider)
    mock_provider_1.chat = AsyncMock(side_effect=ProviderUnavailableError("provider1"))

    mock_provider_2 = MagicMock(spec=LLMProvider)
    mock_provider_2.chat = AsyncMock(side_effect=ProviderUnavailableError("provider2"))

    chain = FallbackChain([mock_provider_1, mock_provider_2])

    with pytest.raises(NoValidProviderError):
        await chain.chat("test")

    mock_provider_1.chat.assert_called_once_with(question="test")
    mock_provider_2.chat.assert_called_once_with(question="test")
