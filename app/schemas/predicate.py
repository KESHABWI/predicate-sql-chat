"""Backward compatibility shim re-exporting predicate schemas from domain and infrastructure."""

from app.domain.predicates import (
    ComparisonOperator,
    LogicalOperator,
    FilterCondition,
    PredicateExpression,
    QueryResult,
)
from app.infrastructure.llm.structured_output import (
    FilterConditionStructured,
    PredicateExpressionStructured,
)
