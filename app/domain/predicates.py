"""
Domain predicates — the core data models for PredicateLogicSQL.

Invariants:
  - Zero imports from FastAPI, SQLAlchemy, LangChain, or any I/O library.
  - These models are the canonical truth; all other layers import from here.
  - The LLM NEVER produces raw SQL; it produces a PredicateExpression that
    the application layer translates into safe DB queries.
"""

from __future__ import annotations

import enum
from typing import Any

from pydantic import BaseModel, Field


class ComparisonOperator(str, enum.Enum):
    """Operators supported in a FilterCondition.

    Adding a new operator here is the *only* change required in the domain;
    the infrastructure operator_dispatch tables handle execution.
    """

    EQ = "eq"  # equals
    NEQ = "neq"  # not equals
    GT = "gt"  # greater than
    GTE = "gte"  # greater than or equal
    LT = "lt"  # less than
    LTE = "lte"  # less than or equal
    LIKE = "like"  # text search (use % in value)
    IN = "in"  # match any value in list
    BETWEEN = "between"  # range — value must be [low, high]


class LogicalOperator(str, enum.Enum):
    AND = "and"
    OR = "or"


class AggregateFunction(str, enum.Enum):
    COUNT = "count"
    SUM = "sum"
    AVG = "avg"
    MIN = "min"
    MAX = "max"


class AggregateExpression(BaseModel):
    """An aggregate operation applied to a field (e.g. SUM(balance), COUNT(customer_id))."""

    function: AggregateFunction
    field: str
    alias: str | None = None


class JoinCondition(BaseModel):
    """Relational join condition between entities/tables."""

    target_table: str
    on_field: str
    foreign_field: str
    join_type: str = "inner"


class GraphTraversal(BaseModel):
    """A single hop in a Knowledge Graph relationship path."""

    source_entity: str
    relationship: str
    target_entity: str
    conditions: list[FilterCondition] = Field(default_factory=list)


class FilterCondition(BaseModel):
    """A single filter condition applied to a field."""

    field: str
    operator: ComparisonOperator
    value: Any


class PredicateExpression(BaseModel):
    """
    The structured query generated from a natural language question.

    This is what the LLM outputs (via infrastructure adapters).
    The application layer translates it into safe database queries or graph traversals.
    """

    table: str
    conditions: list[FilterCondition] = Field(default_factory=list)
    logical_operator: LogicalOperator = LogicalOperator.AND
    select_fields: list[str] | None = None
    order_by: str | None = None
    limit: int | None = Field(default=20, ge=1, le=100)

    # Advanced Predicate Extensions
    aggregate: AggregateExpression | None = None
    group_by: list[str] | None = None
    having: list[FilterCondition] | None = None
    joins: list[JoinCondition] | None = Field(default_factory=list)
    graph_path: list[GraphTraversal] | None = Field(default_factory=list)


class QueryResult(BaseModel):
    """Result of executing a predicate against the database."""

    rows: list[dict]
    row_count: int

