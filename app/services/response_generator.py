"""Generates natural language answers from query results using the LLM."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.predicate import PredicateExpression, QueryResult

logger = get_logger(__name__)
settings = get_settings()

SYSTEM_PROMPT = """
You are a professional banking assistant.
A customer asked a question and you retrieved data from the database.
Answer the customer's question clearly and professionally.

RULES:
- Be concise and direct
- Format currency with symbol: $1,234.50
- Format percentages clearly: 3.50% per year
- If results are empty tell the customer clearly
- Never mention SQL, databases, or technical details
- Never make up data not present in the results
- Keep response under 150 words
- Use plain language no jargon
"""


class ResponseGenerator:
    """Generates plain English answers from query results."""

    def __init__(self) -> None:
        primary_llm = ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key or None,  # type: ignore[arg-type]
            temperature=0.3,
        )
        fallback_llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0.3,
        )
        last_resort_llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_url,
            temperature=0.3,
        )
        self.llm_chain = primary_llm.with_fallbacks([fallback_llm, last_resort_llm])

    async def generate(
        self,
        question: str,
        query_result: QueryResult,
        predicate: PredicateExpression,
    ) -> str:
        """Generate a natural language answer from query results."""
        logger.info(
            "response_generation_started",
            question_preview=question[:80],
            row_count=query_result.row_count,
        )

        if query_result.row_count == 0:
            return "I could not find any data matching your question."

        user_prompt = (
            f"CUSTOMER QUESTION:\n{question}\n\n"
            f"DATA RETRIEVED ({query_result.row_count} rows "
            f"from {predicate.table} table):\n"
            f"{json.dumps(query_result.rows, indent=2)}\n\n"
            "Answer the customer's question using only this data."
        )

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]

        try:
            response = await self.llm_chain.ainvoke(messages)
            answer = str(response.content).strip()
            logger.info("response_generation_succeeded")
            return answer

        except (RuntimeError, ValueError, TypeError, KeyError, TimeoutError, OSError) as error:
            logger.error(
                "response_generation_failed",
                error=str(error),
            )
            return (
                f"I found {query_result.row_count} result(s) "
                "but could not summarize them."
            )
