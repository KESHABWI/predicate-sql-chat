"""
Backward compatibility shim re-exporting predicate schemas from domain and infrastructure.

Import from this module instead of directly from ``app.domain.predicates`` to keep
consumer code decoupled from internal module locations.
"""

from __future__ import annotations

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
    "PredicateExpressionStructured",
    "QueryResult",
]

