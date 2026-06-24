"""NLP Parser: converts natural language questions into PredicateExpression objects."""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.predicate import PredicateExpression, PredicateExpressionStructured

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
  entities   — EAV table for dynamic bank facts (interest rates, fees)

OPERATOR REFERENCE:
  eq   → exact match          (field equals value)
  neq  → not equal
  gt   → greater than         (numbers)
  gte  → greater than or equal
  lt   → less than
  lte  → less than or equal
  like → text search          (use % wildcards e.g. "%savings%")
  in   → match list of values (use a list)

SECURITY RULES:
  - NEVER include national_id in select_fields
  - NEVER include date_of_birth unless explicitly asked
  - Set cannot_answer=true if question is outside banking scope

EXAMPLES:
  "What is my account balance?"
    table: accounts
    conditions: []
    select_fields: [account_number, account_type, current_balance, currency]

  "Do I have an active loan?"
    table: loans
    conditions: [{field: loan_status, operator: eq, value: active}]
    select_fields: [loan_reference, loan_type, outstanding_balance, monthly_installment]

  "What is the savings interest rate?"
    table: entities
    conditions: [{field: entity_type, operator: eq, value: interest_rate}]
    select_fields: [entity_name, entity_type, rate_value, rate_unit, applies_to]
    limit: 10

  "What is my KYC status?"
    table: customers
    conditions: []
    select_fields: [full_name, kyc_status, risk_rating]
"""


class NLPParser:
    """
    Converts natural language questions into PredicateExpression objects.

    Uses LangChain structured output so the LLM fills in a typed
    Pydantic object directly — no JSON parsing needed.

    Fallback chain: Groq → Gemini → Ollama
    """

    def __init__(self) -> None:
        primary_llm = ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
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

        # Build fallback chain then apply structured output
        base_chain = primary_llm.with_fallbacks(
            [fallback_llm, last_resort_llm]
        )
        self.structured_chain = base_chain.with_structured_output(
            PredicateExpressionStructured,
        )
        self.last_provider: str = "groq"

    async def parse(
        self,
        question: str,
        schema_description: str,
    ) -> PredicateExpression | None:
        """
        Parse a natural language question into a PredicateExpression.

        Steps:
        1. Build prompt with schema + question
        2. Call structured LLM chain
        3. If cannot_answer → return None
        4. Convert to PredicateExpression and return
        5. On any error → log and return None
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
            structured_output: PredicateExpressionStructured = (
                await self.structured_chain.ainvoke(messages)
            )

            if structured_output.cannot_answer:
                logger.warning(
                    "nlp_parser_cannot_answer",
                    reason=structured_output.cannot_answer_reason,
                    question=question,
                )
                return None

            predicate = structured_output.to_predicate_expression()

            logger.info(
                "nlp_parsing_succeeded",
                table=predicate.table if predicate else None,
                condition_count=len(predicate.conditions) if predicate else 0,
            )

            return predicate

        except Exception as error:
            logger.error(
                "nlp_parsing_failed",
                error=str(error),
                error_type=type(error).__name__,
                question=question,
            )
            return None

    def _build_prompt(self, question: str, schema_description: str) -> str:
        """Build the human turn prompt."""
        return (
            f"SCHEMA:\n{schema_description}\n\n"
            f"QUESTION:\n{question}\n\n"
            "Fill in the structured predicate using ONLY the schema above."
        )
