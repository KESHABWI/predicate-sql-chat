"""Unit tests for individual LLM provider integrations (Groq, Gemini, Ollama)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import ProviderUnavailableError
from app.domain.predicates import PredicateExpression, QueryResult
from app.infrastructure.llm.structured_output import (
    FilterConditionStructured,
    PredicateExpressionStructured,
)

# Ensure we mock the settings or environment keys before importing/instantiating
with patch.dict(
    "os.environ",
    {
        "GROQ_API_KEY": "mock-groq-key",
        "GEMINI_API_KEY": "mock-gemini-key",
    },
):
    from app.infrastructure.llm.gemini_provider import GeminiProvider
    from app.infrastructure.llm.groq_provider import GroqProvider
    from app.infrastructure.llm.ollama_provider import OllamaProvider


@pytest.mark.asyncio
@patch("app.infrastructure.llm.groq_provider.ChatGroq")
async def test_groq_provider_generate_predicate_success(
    mock_chat_groq: MagicMock,
) -> None:
    """Test successful predicate generation with Groq structured output."""
    mock_llm_instance = MagicMock()
    mock_chat_groq.return_value = mock_llm_instance

    # mock the with_structured_output chain
    mock_structured_chain = AsyncMock()
    mock_llm_instance.with_structured_output.return_value = mock_structured_chain

    # Mock success return from the structured chain
    mock_output = PredicateExpressionStructured(
        table="accounts",
        conditions=[
            FilterConditionStructured(field="balance", operator="gt", value=1000)
        ],
        logical_operator="and",
        limit=20,
        cannot_answer=False,
    )
    mock_structured_chain.ainvoke.return_value = mock_output

    provider = GroqProvider()
    predicate = await provider.generate_predicate(
        "What accounts have balance > 1000?", "schema..."
    )

    assert predicate is not None
    assert predicate.table == "accounts"
    assert len(predicate.conditions) == 1
    assert predicate.conditions[0].field == "balance"


@pytest.mark.asyncio
@patch("app.infrastructure.llm.groq_provider.ChatGroq")
async def test_groq_provider_unavailable(mock_chat_groq: MagicMock) -> None:
    """Test ProviderUnavailableError is raised on Groq API connection error."""
    mock_llm_instance = MagicMock()
    mock_chat_groq.return_value = mock_llm_instance

    mock_structured_chain = AsyncMock()
    mock_llm_instance.with_structured_output.return_value = mock_structured_chain

    # Simulate API failure
    mock_structured_chain.ainvoke.side_effect = Exception("API Connection Failed")

    provider = GroqProvider()
    with pytest.raises(ProviderUnavailableError) as exc_info:
        await provider.generate_predicate("test question", "schema...")

    assert "groq" in str(exc_info.value)


@pytest.mark.asyncio
@patch("app.infrastructure.llm.gemini_provider.ChatGoogleGenerativeAI")
async def test_gemini_provider_generate_response_success(
    mock_chat_gemini: MagicMock,
) -> None:
    """Test Gemini provider natural language response generation."""
    mock_pred_llm = MagicMock()
    mock_chat_llm = AsyncMock()
    mock_chat_gemini.side_effect = [mock_pred_llm, mock_chat_llm]

    mock_response = MagicMock()
    mock_response.content = "Your savings account balance is $1,234.50."
    mock_chat_llm.ainvoke.return_value = mock_response

    provider = GeminiProvider()
    result = QueryResult(rows=[{"balance": 1234.5}], row_count=1)
    predicate = PredicateExpression(table="accounts")

    answer = await provider.generate_response("What is my balance?", predicate, result)
    assert answer == "Your savings account balance is $1,234.50."


@pytest.mark.asyncio
@patch("app.infrastructure.llm.ollama_provider.ChatOllama")
async def test_ollama_provider_chat_success(mock_chat_ollama: MagicMock) -> None:
    """Test Ollama conversational chat fallback invocation."""
    mock_pred_llm = MagicMock()
    mock_chat_llm = AsyncMock()
    mock_chat_ollama.side_effect = [mock_pred_llm, mock_chat_llm]

    mock_response = MagicMock()
    mock_response.content = "Hello, I am NovBank support."
    mock_chat_llm.ainvoke.return_value = mock_response

    provider = OllamaProvider()
    answer = await provider.chat("Hello")
    assert answer == "Hello, I am NovBank support."
