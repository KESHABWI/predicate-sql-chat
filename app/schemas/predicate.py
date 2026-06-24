"""Pydantic schemas for predicate logic and structured LLM output."""

import enum
from typing import Any
from pydantic import BaseModel, Field


class ComparisonOperator(str, enum.Enum):
    EQ   = "eq"
    NEQ  = "neq"
    GT   = "gt"
    GTE  = "gte"
    LT   = "lt"
    LTE  = "lte"
    LIKE = "like"
    IN   = "in"


class LogicalOperator(str, enum.Enum):
    AND = "and"
    OR  = "or"


class FilterCondition(BaseModel):
    """A single filter condition."""
    field: str
    operator: ComparisonOperator
    value: Any


class PredicateExpression(BaseModel):
    """The structured query generated from a natural language question."""
    table: str
    conditions: list[FilterCondition] = Field(default_factory=list)
    logical_operator: LogicalOperator = LogicalOperator.AND
    select_fields: list[str] | None = None
    order_by: str | None = None
    limit: int | None = Field(default=20, ge=1, le=100)


class QueryResult(BaseModel):
    """Result of executing a predicate against the database."""
    rows: list[dict]
    row_count: int


# ── Structured output model (LLM fills this in directly) ──────────────────

class FilterConditionStructured(BaseModel):
    """Single filter condition for LLM structured output."""
    field: str = Field(
        description="Column name to filter on. Must exist in the table."
    )
    operator: str = Field(
        description="One of: eq, neq, gt, gte, lt, lte, like, in"
    )
    value: str | int | float | bool | list = Field(
        description="Value to compare. Use list for 'in'. Use % for 'like'."
    )


class PredicateExpressionStructured(BaseModel):
    """
    Structured output schema the LLM fills in directly.
    No JSON parsing needed — LangChain validates this automatically.
    """
    table: str = Field(
        description="Table to query. One of: customers, accounts, loans, entities"
    )
    conditions: list[FilterConditionStructured] = Field(
        default_factory=list,
        description="Filter conditions. Empty list returns all rows.",
    )
    logical_operator: str = Field(
        default="and",
        description="'and' means all conditions must match. 'or' means any.",
    )
    select_fields: list[str] | None = Field(
        default=None,
        description="Columns to return. null means all. NEVER include national_id.",
    )
    order_by: str | None = Field(
        default=None,
        description="Column to sort results by.",
    )
    limit: int | None = Field(
        default=20,
        ge=1,
        le=100,
        description="Max rows to return. Default 20. Max 100.",
    )
    cannot_answer: bool = Field(
        default=False,
        description="Set true if question cannot be answered from schema.",
    )
    cannot_answer_reason: str | None = Field(
        default=None,
        description="Why cannot_answer is true. null otherwise.",
    )

    def to_predicate_expression(self) -> PredicateExpression | None:
        """Convert to PredicateExpression. Returns None if cannot_answer."""
        if self.cannot_answer:
            return None

        mapped_conditions = [
            FilterCondition(
                field=condition.field,
                operator=ComparisonOperator(condition.operator.lower()),
                value=condition.value,
            )
            for condition in self.conditions
        ]

        return PredicateExpression(
            table=self.table,
            conditions=mapped_conditions,
            logical_operator=LogicalOperator(self.logical_operator.lower()),
            select_fields=self.select_fields,
            order_by=self.order_by,
            limit=self.limit,
        )
