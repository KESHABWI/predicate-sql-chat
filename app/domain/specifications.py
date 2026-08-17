"""
Specification pattern for PredicateExpression validation.

Usage
-----
Each Specification encapsulates ONE validation rule and is independently
testable without any I/O.  Compose specs with & / | / ~ operators:

    spec = AllowedTableSpec() & NoRawSQLTokensSpec() & NoBannedFieldsSpec()
    if not spec.is_satisfied_by(predicate):
        raise PredicateValidationError(spec.reason(predicate))

Extending
---------
To add a new rule, create a subclass of Specification[PredicateExpression]
and AND it into PREDICATE_VALID_SPEC.  No existing code changes required.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from app.domain.predicates import ComparisonOperator, PredicateExpression

T = TypeVar("T")

# ── Sentinel patterns ──────────────────────────────────────────────────────

_SQL_INJECTION_PATTERN = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|EXEC|UNION|SELECT|TRUNCATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

ALLOWED_TABLES: frozenset[str] = frozenset(
    {"customers", "accounts", "loans", "entities", "graph"}
)

# Fields that must never appear in select_fields regardless of user intent.
BANNED_SELECT_FIELDS: frozenset[str] = frozenset({"national_id"})

# Fields requiring explicit user request — not currently enforced at predicate
# level but documented here for future Specification extension.
SENSITIVE_FIELDS: frozenset[str] = frozenset({"date_of_birth"})


# ── Abstract base ──────────────────────────────────────────────────────────


class Specification(ABC, Generic[T]):
    """Abstract base for composable, independently testable specifications."""

    @abstractmethod
    def is_satisfied_by(self, candidate: T) -> bool:
        """Return True if the candidate satisfies this specification."""
        ...

    def reason(self, candidate: T) -> str:  # noqa: ARG002
        """Human-readable explanation when is_satisfied_by() returns False."""
        return f"{self.__class__.__name__} not satisfied"

    def __and__(self, other: "Specification[T]") -> "AndSpecification[T]":
        return AndSpecification(self, other)

    def __or__(self, other: "Specification[T]") -> "OrSpecification[T]":
        return OrSpecification(self, other)

    def __invert__(self) -> "NotSpecification[T]":
        return NotSpecification(self)


class AndSpecification(Specification[T]):
    def __init__(self, left: Specification[T], right: Specification[T]) -> None:
        self._left = left
        self._right = right

    def is_satisfied_by(self, candidate: T) -> bool:
        return self._left.is_satisfied_by(candidate) and self._right.is_satisfied_by(
            candidate
        )

    def reason(self, candidate: T) -> str:
        if not self._left.is_satisfied_by(candidate):
            return self._left.reason(candidate)
        return self._right.reason(candidate)


class OrSpecification(Specification[T]):
    def __init__(self, left: Specification[T], right: Specification[T]) -> None:
        self._left = left
        self._right = right

    def is_satisfied_by(self, candidate: T) -> bool:
        return self._left.is_satisfied_by(candidate) or self._right.is_satisfied_by(
            candidate
        )

    def reason(self, candidate: T) -> str:
        return f"{self._left.reason(candidate)} OR {self._right.reason(candidate)}"


class NotSpecification(Specification[T]):
    def __init__(self, spec: Specification[T]) -> None:
        self._spec = spec

    def is_satisfied_by(self, candidate: T) -> bool:
        return not self._spec.is_satisfied_by(candidate)

    def reason(self, candidate: T) -> str:
        return f"Expected NOT: {self._spec.reason(candidate)}"


# ── Concrete Specifications ────────────────────────────────────────────────


class AllowedTableSpec(Specification[PredicateExpression]):
    """Target table must be one of the valid logical tables (or 'graph')."""

    def is_satisfied_by(self, candidate: PredicateExpression) -> bool:
        return candidate.table in ALLOWED_TABLES

    def reason(self, candidate: PredicateExpression) -> str:
        return (
            f"Table '{candidate.table}' is not allowed. "
            f"Allowed: {sorted(ALLOWED_TABLES)}"
        )


class NoRawSQLTokensSpec(Specification[PredicateExpression]):
    """Field names and values must not contain raw SQL keywords (injection guard)."""

    def is_satisfied_by(self, candidate: PredicateExpression) -> bool:
        if candidate.table and _SQL_INJECTION_PATTERN.search(candidate.table):
            return False
        if candidate.order_by and _SQL_INJECTION_PATTERN.search(candidate.order_by):
            return False
        for cond in candidate.conditions:
            if _SQL_INJECTION_PATTERN.search(cond.field):
                return False
            if isinstance(cond.value, str) and _SQL_INJECTION_PATTERN.search(
                cond.value
            ):
                return False
            if isinstance(cond.value, list):
                for v in cond.value:
                    if isinstance(v, str) and _SQL_INJECTION_PATTERN.search(v):
                        return False
        if candidate.aggregate and _SQL_INJECTION_PATTERN.search(candidate.aggregate.field):
            return False
        if candidate.joins:
            for j in candidate.joins:
                if _SQL_INJECTION_PATTERN.search(j.target_table) or _SQL_INJECTION_PATTERN.search(j.on_field) or _SQL_INJECTION_PATTERN.search(j.foreign_field):
                    return False
        if candidate.graph_path:
            for hop in candidate.graph_path:
                if _SQL_INJECTION_PATTERN.search(hop.source_entity) or _SQL_INJECTION_PATTERN.search(hop.relationship) or _SQL_INJECTION_PATTERN.search(hop.target_entity):
                    return False
        return True

    def reason(self, candidate: PredicateExpression) -> str:
        return "Predicate contains SQL injection tokens in field, order_by, or value"


class NoBannedFieldsSpec(Specification[PredicateExpression]):
    """Banned fields must never appear in select_fields."""

    def is_satisfied_by(self, candidate: PredicateExpression) -> bool:
        if not candidate.select_fields:
            return True
        return not BANNED_SELECT_FIELDS.intersection(candidate.select_fields)

    def reason(self, candidate: PredicateExpression) -> str:
        banned = BANNED_SELECT_FIELDS.intersection(candidate.select_fields or [])
        return f"select_fields contains banned field(s): {sorted(banned)}"


class LimitBoundsSpec(Specification[PredicateExpression]):
    """Limit must be between 1 and 100 inclusive (None is allowed — means default)."""

    def is_satisfied_by(self, candidate: PredicateExpression) -> bool:
        if candidate.limit is None:
            return True
        return 1 <= candidate.limit <= 100

    def reason(self, candidate: PredicateExpression) -> str:
        return f"limit={candidate.limit} is outside the allowed range [1, 100]"


class ValidOperatorSpec(Specification[PredicateExpression]):
    """All condition operators must be known ComparisonOperator enum members."""

    _valid: frozenset[str] = frozenset(op.value for op in ComparisonOperator)

    def is_satisfied_by(self, candidate: PredicateExpression) -> bool:
        return all(cond.operator.value in self._valid for cond in candidate.conditions)

    def reason(self, candidate: PredicateExpression) -> str:
        invalid = [
            cond.operator
            for cond in candidate.conditions
            if cond.operator.value not in self._valid
        ]
        return f"Invalid operator(s): {invalid}"


# ── Composite — the default validation spec applied at the application boundary

PREDICATE_VALID_SPEC: Specification[PredicateExpression] = (
    AllowedTableSpec()
    & NoRawSQLTokensSpec()
    & NoBannedFieldsSpec()
    & LimitBoundsSpec()
    & ValidOperatorSpec()
)
