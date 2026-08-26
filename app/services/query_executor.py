"""Executes PredicateExpression objects against the EAV database."""
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Attribute, Entity, EntityValue
from app.schemas.predicate import (
    ComparisonOperator,
    FilterCondition,
    LogicalOperator,
    PredicateExpression,
    QueryResult,
)

logger = get_logger(__name__)

# Columns that actually exist on the Entity model
ENTITY_MODEL_COLUMNS = {
    "entity_id",
    "entity_name",
    "entity_type",
    "description",
    "created_at",
}

_PYTHON_HANDLERS: dict[ComparisonOperator, Any] = {
    ComparisonOperator.EQ: lambda r, v: str(r).lower() == str(v).lower(),
    ComparisonOperator.NEQ: lambda r, v: str(r).lower() != str(v).lower(),
    ComparisonOperator.GT: lambda r, v: float(r) > float(v),
    ComparisonOperator.GTE: lambda r, v: float(r) >= float(v),
    ComparisonOperator.LT: lambda r, v: float(r) < float(v),
    ComparisonOperator.LTE: lambda r, v: float(r) <= float(v),
    ComparisonOperator.LIKE: lambda r, v: str(v).replace("%", "").lower() in str(r).lower(),
    ComparisonOperator.IN: lambda r, v: str(r).lower() in [str(x).lower() for x in v],
}

_SQL_HANDLERS: dict[ComparisonOperator, Any] = {
    ComparisonOperator.EQ: lambda col, val: col == val,
    ComparisonOperator.NEQ: lambda col, val: col != val,
    ComparisonOperator.GT: lambda col, val: col > val,
    ComparisonOperator.GTE: lambda col, val: col >= val,
    ComparisonOperator.LT: lambda col, val: col < val,
    ComparisonOperator.LTE: lambda col, val: col <= val,
    ComparisonOperator.LIKE: lambda col, val: col.like(val),
    ComparisonOperator.IN: lambda col, val: col.in_(val),
}


def _project_and_paginate(
    rows: list[dict[str, Any]], predicate: PredicateExpression
) -> list[dict[str, Any]]:
    """Apply select_fields projection, ordering, and limit bounds to result rows."""
    result = rows
    if predicate.select_fields:
        result = [
            {k: v for k, v in row.items() if k in predicate.select_fields}
            for row in result
        ]
    if predicate.order_by:
        order_field = predicate.order_by
        result = sorted(result, key=lambda row: str(row.get(order_field) or ""))
    limit = predicate.limit or 20
    return result[:limit]


class QueryExecutor:
    """Executes a PredicateExpression against the EAV database."""

    async def execute(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> QueryResult:
        """Execute a predicate and return rows as a list of dicts."""
        logger.info(
            "query_execution_started",
            table=predicate.table,
            condition_count=len(predicate.conditions),
            limit=predicate.limit,
        )

        if predicate.table == "entities":
            rows = await self._execute_entities(predicate, session)
        else:
            rows = await self._execute_eav_lookup(predicate, session)

        logger.info(
            "query_execution_completed",
            table=predicate.table,
            row_count=len(rows),
        )
        return QueryResult(rows=rows, row_count=len(rows))

    async def _execute_entities(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """
        Query the entities table and enrich each row with
        its attribute values from entity_values.
        """
        query = select(Entity)

        where_clauses = [
            clause
            for cond in predicate.conditions
            if cond.field in ENTITY_MODEL_COLUMNS
            for col in [getattr(Entity, cond.field, None)]
            if col is not None
            for clause in [self._build_clause(col, cond)]
            if clause is not None
        ]

        if where_clauses:
            combiner = and_ if predicate.logical_operator == LogicalOperator.AND else or_
            query = query.where(combiner(*where_clauses))

        limit = predicate.limit or 20
        query = query.limit(limit)

        result = await session.execute(query)
        entities = list(result.scalars().all())

        if not entities:
            return []

        entity_attrs = await self._get_entities_attributes_batch(session, entities)

        enriched_rows: list[dict[str, Any]] = [
            {
                "entity_name": entity.entity_name,
                "entity_type": entity.entity_type,
                **entity_attrs.get(entity.entity_id, {}),
            }
            for entity in entities
        ]

        return _project_and_paginate(enriched_rows, predicate)

    async def _execute_eav_lookup(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """
        Query logical tables (customers, accounts, loans)
        by reading EAV entities and reconstructing rows in batched queries.
        """
        table_to_entity_type = {
            "customers": "customer",
            "accounts": "account",
            "loans": "loan",
        }
        entity_type = table_to_entity_type.get(predicate.table)
        if entity_type is None:
            logger.warning("unknown_table", table=predicate.table)
            return []

        entity_result = await session.execute(
            select(Entity).where(Entity.entity_type == entity_type)
        )
        entities = list(entity_result.scalars().all())
        if not entities:
            return []

        entity_attrs = await self._get_entities_attributes_batch(session, entities)

        all_rows = [
            {
                "entity_name": entity.entity_name,
                "entity_type": entity.entity_type,
                **entity_attrs.get(entity.entity_id, {}),
            }
            for entity in entities
        ]

        filtered_rows = self._apply_conditions(
            all_rows, predicate.conditions, predicate.logical_operator
        )

        return _project_and_paginate(filtered_rows, predicate)

    async def _get_entities_attributes_batch(
        self,
        session: AsyncSession,
        entities: list[Entity],
    ) -> dict[Any, dict[str, Any]]:
        """Fetch all EAV attribute values for multiple entities in chunked queries."""
        if not entities:
            return {}

        chunk_size = 500
        entity_ids = [e.entity_id for e in entities]
        entity_attrs: dict[Any, dict[str, Any]] = {e.entity_id: {} for e in entities}

        for i in range(0, len(entity_ids), chunk_size):
            chunk_ids = entity_ids[i : i + chunk_size]
            value_result = await session.execute(
                select(EntityValue, Attribute)
                .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
                .where(EntityValue.entity_id.in_(chunk_ids))
            )
            for entity_value, attribute in value_result.all():
                entity_attrs[entity_value.entity_id][attribute.attribute_name] = (
                    self._extract_value(entity_value)
                )
        return entity_attrs

    def _apply_conditions(
        self,
        rows: list[dict[str, Any]],
        conditions: list[FilterCondition],
        logical_operator: LogicalOperator,
    ) -> list[dict[str, Any]]:
        """Filter rows in Python based on predicate conditions."""
        if not conditions:
            return rows

        if logical_operator == LogicalOperator.AND:
            return [
                row
                for row in rows
                if all(self._check_condition(row, cond) for cond in conditions)
            ]
        return [
            row
            for row in rows
            if any(self._check_condition(row, cond) for cond in conditions)
        ]

    def _check_condition(
        self,
        row: dict[str, Any],
        condition: FilterCondition,
    ) -> bool:
        """Check if a single row satisfies a single condition."""
        row_value = row.get(condition.field)
        if row_value is None:
            return False

        handler = _PYTHON_HANDLERS.get(condition.operator)
        if handler is None:
            return False

        try:
            return bool(handler(row_value, condition.value))
        except (ValueError, TypeError):
            return False

    def _build_clause(self, column: Any, condition: FilterCondition) -> Any:
        """Build a SQLAlchemy WHERE clause for direct column queries."""
        handler = _SQL_HANDLERS.get(condition.operator)
        return handler(column, condition.value) if handler else None

    def _extract_value(self, ev: EntityValue) -> str | float | bool | None:
        """Return the populated value from an EntityValue row."""
        if ev.string_value is not None:
            return ev.string_value
        if ev.number_value is not None:
            return float(ev.number_value)
        if ev.boolean_value is not None:
            return ev.boolean_value
        if ev.text_value is not None:
            return ev.text_value
        if ev.json_value is not None:
            return ev.json_value
        return str(ev.date_value) if ev.date_value is not None else None
