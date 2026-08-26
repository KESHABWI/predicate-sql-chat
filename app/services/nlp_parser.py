"""NLP Parser: converts natural language questions into PredicateExpression objects."""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.predicate import (
    PredicateExpression,
    PredicateExpressionStructured,
)

logger = get_logger(__name__)
settings = get_settings()


SYSTEM_PROMPT = """
You are a banking assistant. Convert the customer's natural language 
question into a structured predicate query.

Use ONLY the table and columns shown in the schema provided below.
Never invent table or column names.

AVAILABLE TABLES:
  customers  — customer personal info and KYC status
  accounts   — bank accounts with balances
  loans      — loan products with outstanding balances
  entities   — EAV table for dynamic bank facts

SECURITY RULES:
  - NEVER include national_id in select_fields
  - NEVER include date_of_birth unless explicitly asked
  - Set cannot_answer=true if question is outside banking scope
"""


CHAT_SYSTEM_PROMPT = """
You are a helpful banking assistant.

Your job:
- Answer greetings normally.
- Answer general banking questions.
- Explain banking concepts.
- Be polite and concise.

Rules:
- Do not invent customer records.
- Do not claim you queried the database.
- If user asks for customer/account information, explain that you need a database query.
"""


class NLPParser:
    """
    Converts natural language banking questions into PredicateExpression objects.

    Uses an LLM fallback chain (Groq → Gemini → Ollama) with structured output
    to parse questions, and a plain chat chain for conversational fallback.
    """

    def __init__(self) -> None:
        primary_llm = ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key or None,  # type: ignore[arg-type]
            temperature=0,
        )

        fallback_llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0,
        )

        last_resort_llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_url,
            temperature=0,
        )

        # LLM fallback chain
        base_chain = primary_llm.with_fallbacks([fallback_llm, last_resort_llm])

        # Predicate generation chain
        self.structured_chain = base_chain.with_structured_output(
            PredicateExpressionStructured
        )

        # Normal chat chain
        self.chat_chain = base_chain

    async def parse(
        self,
        question: str,
        schema_description: str,
    ) -> PredicateExpression | None:
        """
        Convert a natural language question into a PredicateExpression.

        Returns None if the question is out of scope or parsing fails.
        """
        logger.info(
            "nlp_parsing_started",
            question_preview=question[:80],
        )

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=self._build_prompt(question, schema_description)),
        ]

        try:
            raw_output = await self.structured_chain.ainvoke(messages)
            structured_output = (
                PredicateExpressionStructured(**raw_output)
                if isinstance(raw_output, dict)
                else raw_output
            )

            if structured_output.cannot_answer:
                logger.warning(
                    "nlp_parser_cannot_answer",
                    question=question,
                    reason=structured_output.cannot_answer_reason,
                )

                return None

            predicate = structured_output.to_predicate_expression()

            return predicate

        except (RuntimeError, ValueError, TypeError, KeyError, TimeoutError, OSError) as error:
            logger.error(
                "nlp_parsing_failed",
                error=str(error),
            )

            return None

    async def chat(
        self,
        question: str,
    ) -> str:
        """
        Normal conversation fallback.
        Used when no database predicate is generated.
        """

        messages = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT),
            HumanMessage(content=question),
        ]

        try:
            response = await self.chat_chain.ainvoke(messages)

            return str(response.content)

        except (RuntimeError, ValueError, TypeError, KeyError, TimeoutError, OSError) as error:
            logger.error(
                "chat_fallback_failed",
                error=str(error),
            )

            return "Sorry, I am unable to answer right now."

    def _build_prompt(
        self,
        question: str,
        schema_description: str,
    ) -> str:
        """Assemble the user message for the structured output LLM call."""
        return (
            f"SCHEMA:\n"
            f"{schema_description}\n\n"
            f"QUESTION:\n"
            f"{question}\n\n"
            "Fill the predicate using only this schema."
        )
