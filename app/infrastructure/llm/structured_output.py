"""
LangChain-specific Pydantic models for structured LLM output.

These live in the infrastructure layer because they are tightly coupled to
LangChain's `with_structured_output()` API.  The domain layer's
PredicateExpression is the clean, I/O-free version; these models are the
LangChain "adapter" that translate between LLM output and the domain model.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.domain.predicates import (
    ComparisonOperator,
    FilterCondition,
    LogicalOperator,
    PredicateExpression,
)


class FilterConditionStructured(BaseModel):
    """Single filter condition as the LLM fills it in."""

    field: str = Field(
        description="Column name to filter on. Must exist in the table."
    )
    operator: str = Field(
        description="One of: eq, neq, gt, gte, lt, lte, like, in"
    )
    value: str | int | float | bool | list[Any] = Field(
        description="Value to compare. Use list for 'in'. Use % for 'like'."
    )


class PredicateExpressionStructured(BaseModel):
    """
    Structured output schema the LLM fills in directly.

    LangChain validates this automatically via with_structured_output();
    no manual JSON parsing is needed.  Call to_predicate_expression() to
    obtain the domain-layer PredicateExpression.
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
        """Convert to the domain PredicateExpression. Returns None if cannot_answer."""
        if self.cannot_answer:
            return None

        mapped_conditions = [
            FilterCondition(
                field=cond.field,
                operator=ComparisonOperator(cond.operator.lower()),
                value=cond.value,
            )
            for cond in self.conditions
        ]

        return PredicateExpression(
            table=self.table,
            conditions=mapped_conditions,
            logical_operator=LogicalOperator(self.logical_operator.lower()),
            select_fields=self.select_fields,
            order_by=self.order_by,
            limit=self.limit,
        )
