"""
Operator dispatch tables for EAV query execution.

Both SQL-level (SQLAlchemy column expressions) and Python-level (in-memory)
operator handlers live here so that adding a new operator (e.g. BETWEEN)
requires ONE new entry in each table — no if/elif chains anywhere.

SQL handlers are used by EntityRepository for direct entities-table queries.
Python handlers are used by the logical-table repositories (accounts, customers,
loans) which fetch all rows of a type, then filter in Python (EAV tradeoff).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import Column
from sqlalchemy.sql.elements import ColumnElement

from app.domain.predicates import ComparisonOperator

# ── SQL-level operator handlers ────────────────────────────────────────────
# Each callable receives (column, value) and returns a SQLAlchemy clause.

SQL_OPERATOR_HANDLERS: dict[
    ComparisonOperator,
    Callable[[Column[Any], Any], ColumnElement[bool]],
] = {
    ComparisonOperator.EQ: lambda col, val: col == val,
    ComparisonOperator.NEQ: lambda col, val: col != val,
    ComparisonOperator.GT: lambda col, val: col > val,
    ComparisonOperator.GTE: lambda col, val: col >= val,
    ComparisonOperator.LT: lambda col, val: col < val,
    ComparisonOperator.LTE: lambda col, val: col <= val,
    ComparisonOperator.LIKE: lambda col, val: col.like(val),
    ComparisonOperator.IN: lambda col, val: col.in_(val),
    ComparisonOperator.BETWEEN: lambda col, val: col.between(val[0], val[1]),
}


# ── Python-level operator handlers ─────────────────────────────────────────
# Each callable receives (row_value, condition_value) and returns bool.
# Both arguments may be None — handlers must guard for that.


def _eq(a: Any, b: Any) -> bool:
    return str(a).lower() == str(b).lower()


def _neq(a: Any, b: Any) -> bool:
    return str(a).lower() != str(b).lower()


def _numeric_compare(a: Any, b: Any, op: str) -> bool:
    """Compare two values numerically using the given operator string."""
    try:
        fa, fb = float(a), float(b)
        return {">":fa > fb, ">=": fa >= fb, "<": fa < fb, "<=": fa <= fb}[op]
    except (TypeError, ValueError):
        return False


def _like(a: Any, b: Any) -> bool:
    pattern = str(b).replace("%", "").lower()
    return pattern in str(a).lower()


def _in(a: Any, b: Any) -> bool:
    values_lower = [str(v).lower() for v in b]
    return str(a).lower() in values_lower


def _between(a: Any, b: Any) -> bool:
    """Return True if a is numerically between b[0] and b[1] inclusive."""
    try:
        fa = float(a)
        low, high = float(b[0]), float(b[1])
        return low <= fa <= high
    except (TypeError, ValueError, IndexError):
        return False


PYTHON_OPERATOR_HANDLERS: dict[ComparisonOperator, Callable[[Any, Any], bool]] = {
    ComparisonOperator.EQ: _eq,
    ComparisonOperator.NEQ: _neq,
    ComparisonOperator.GT: lambda a, b: _numeric_compare(a, b, ">"),
    ComparisonOperator.GTE: lambda a, b: _numeric_compare(a, b, ">="),
    ComparisonOperator.LT: lambda a, b: _numeric_compare(a, b, "<"),
    ComparisonOperator.LTE: lambda a, b: _numeric_compare(a, b, "<="),
    ComparisonOperator.LIKE: _like,
    ComparisonOperator.IN: _in,
    ComparisonOperator.BETWEEN: _between,
}
