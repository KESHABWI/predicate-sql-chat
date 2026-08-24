"""Unit tests for SQL and Python comparison operator dispatch handlers."""

from sqlalchemy import Column, String

from app.domain.predicates import ComparisonOperator
from app.infrastructure.repositories.operator_dispatch import (
    PYTHON_OPERATOR_HANDLERS,
    SQL_OPERATOR_HANDLERS,
)


def test_sql_operator_handlers() -> None:
    """Test SQL clause construction across comparison operators."""
    col = Column("test_col", String)

    # Test simple EQ
    clause = SQL_OPERATOR_HANDLERS[ComparisonOperator.EQ](col, "val")
    assert str(clause) == "test_col = :test_col_1"

    # Test LIKE
    clause = SQL_OPERATOR_HANDLERS[ComparisonOperator.LIKE](col, "%val%")
    assert str(clause) == "test_col LIKE :test_col_1"

    # Test IN
    clause = SQL_OPERATOR_HANDLERS[ComparisonOperator.IN](col, ["val1", "val2"])
    assert str(clause) == "test_col IN (__[POSTCOMPILE_test_col_1])"

    # Test BETWEEN
    clause = SQL_OPERATOR_HANDLERS[ComparisonOperator.BETWEEN](col, [10, 20])
    assert str(clause) == "test_col BETWEEN :test_col_1 AND :test_col_2"


def test_python_operator_handlers() -> None:
    """Test Python in-memory predicate evaluation across operators."""
    # Test EQ
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.EQ](
            "Sarah Mitchell", "sarah mitchell"
        )
        is True
    )
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.EQ](
            "Sarah Mitchell", "James Mitchell"
        )
        is False
    )

    # Test NEQ
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.NEQ](
            "Sarah Mitchell", "James Mitchell"
        )
        is True
    )
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.NEQ](
            "Sarah Mitchell", "sarah mitchell"
        )
        is False
    )

    # Test GT/LT/GTE/LTE
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.GT](10, 5) is True
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.GT](5, 10) is False
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.GT]("10.5", "5.2") is True
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.GT]("invalid", 5) is False

    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.LT](3, 5) is True
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.GTE](5, 5) is True
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.LTE](5, 5) is True

    # Test LIKE
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.LIKE](
            "NovBank International", "%bank%"
        )
        is True
    )
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.LIKE](
            "NovBank International", "novbank"
        )
        is True
    )

    # Test IN
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.IN]("active", ["active", "pending"])
        is True
    )
    assert (
        PYTHON_OPERATOR_HANDLERS[ComparisonOperator.IN]("closed", ["active", "pending"])
        is False
    )

    # Test BETWEEN
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.BETWEEN](15, [10, 20]) is True
    assert PYTHON_OPERATOR_HANDLERS[ComparisonOperator.BETWEEN](5, [10, 20]) is False
