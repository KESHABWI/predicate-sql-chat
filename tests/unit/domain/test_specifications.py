from app.domain.predicates import (
    PredicateExpression,
    FilterCondition,
    ComparisonOperator,
)
from app.domain.specifications import (
    AllowedTableSpec,
    NoRawSQLTokensSpec,
    NoBannedFieldsSpec,
    LimitBoundsSpec,
    ValidOperatorSpec,
    PREDICATE_VALID_SPEC,
)


def test_allowed_table_spec():
    spec = AllowedTableSpec()

    # Valid tables
    for table in ["customers", "accounts", "loans", "entities"]:
        pred = PredicateExpression(table=table)
        assert spec.is_satisfied_by(pred) is True

    # Invalid table
    pred = PredicateExpression(table="invalid_table")
    assert spec.is_satisfied_by(pred) is False
    assert "not allowed" in spec.reason(pred)


def test_no_raw_sql_tokens_spec():
    spec = NoRawSQLTokensSpec()

    # Clean predicate
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(
                field="name", operator=ComparisonOperator.EQ, value="Sarah Mitchell"
            )
        ],
    )
    assert spec.is_satisfied_by(pred) is True

    # SQL Injection in field
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(
                field="name; DROP TABLE entities;",
                operator=ComparisonOperator.EQ,
                value="Sarah Mitchell",
            )
        ],
    )
    assert spec.is_satisfied_by(pred) is False

    # SQL Injection in value
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(
                field="name",
                operator=ComparisonOperator.EQ,
                value="SELECT * FROM accounts",
            )
        ],
    )
    assert spec.is_satisfied_by(pred) is False

    # SQL Injection in order_by
    pred = PredicateExpression(
        table="customers",
        order_by="name; DROP TABLE customers;",
    )
    assert spec.is_satisfied_by(pred) is False

    # SQL Injection in table
    pred = PredicateExpression(
        table="customers; DELETE FROM customers",
    )
    assert spec.is_satisfied_by(pred) is False


def test_no_banned_fields_spec():
    spec = NoBannedFieldsSpec()

    # Clean select fields
    pred = PredicateExpression(table="customers", select_fields=["name", "email"])
    assert spec.is_satisfied_by(pred) is True

    # Banned select field (national_id)
    pred = PredicateExpression(table="customers", select_fields=["name", "national_id"])
    assert spec.is_satisfied_by(pred) is False


def test_limit_bounds_spec():
    spec = LimitBoundsSpec()

    # Valid limit
    pred = PredicateExpression(table="customers", limit=10)
    assert spec.is_satisfied_by(pred) is True

    # Invalid limit (too low)
    pred = PredicateExpression.model_construct(table="customers", limit=0)
    assert spec.is_satisfied_by(pred) is False

    # Invalid limit (too high)
    pred = PredicateExpression.model_construct(table="customers", limit=101)
    assert spec.is_satisfied_by(pred) is False


def test_valid_operator_spec():
    spec = ValidOperatorSpec()

    # Valid operators
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(field="age", operator=ComparisonOperator.GT, value=18)
        ],
    )
    assert spec.is_satisfied_by(pred) is True


def test_composite_predicate_valid_spec():
    # Valid
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(field="name", operator=ComparisonOperator.EQ, value="James")
        ],
        select_fields=["name", "email"],
        limit=20,
    )
    assert PREDICATE_VALID_SPEC.is_satisfied_by(pred) is True

    # Invalid (violates one)
    pred = PredicateExpression(
        table="customers",
        conditions=[
            FilterCondition(field="name", operator=ComparisonOperator.EQ, value="James")
        ],
        select_fields=["national_id"],
        limit=20,
    )
    assert PREDICATE_VALID_SPEC.is_satisfied_by(pred) is False
