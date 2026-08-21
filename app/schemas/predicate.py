"""Backward compatibility shim re-exporting predicate schemas from domain and infrastructure."""

from app.domain.predicates import (
    ComparisonOperator,
    FilterCondition,
    LogicalOperator,
    PredicateExpression,
    QueryResult,
)
from app.infrastructure.llm.structured_output import PredicateExpressionStructured

__all__ = [
    "ComparisonOperator",
    "FilterCondition",
    "LogicalOperator",
    "PredicateExpression",
    "QueryResult",
    "PredicateExpressionStructured",
]
