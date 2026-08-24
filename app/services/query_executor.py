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


class QueryExecutor:
    """
    Executes a PredicateExpression against the EAV database.

    For entities table:
        → queries entities directly then enriches rows with
          attribute values from entity_values

    For logical tables (customers, accounts, loans):
        → reads entities by entity_type then reconstructs
          rows from attribute values
    """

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

        This allows select_fields like rate_value, applies_to
        to work even though they are not columns on Entity.
        """
        query = select(Entity)

        # Build WHERE from conditions
        where_clauses = []
        for condition in predicate.conditions:
            if condition.field in ENTITY_MODEL_COLUMNS:
                column = getattr(Entity, condition.field, None)
                if column is not None:
                    clause = self._build_clause(column, condition)
                    if clause is not None:
                        where_clauses.append(clause)

        if where_clauses:
            if predicate.logical_operator == LogicalOperator.AND:
                query = query.where(and_(*where_clauses))
            else:
                query = query.where(or_(*where_clauses))

        limit = predicate.limit or 20
        query = query.limit(limit)

        result = await session.execute(query)
        entities = list(result.scalars().all())

        if not entities:
            return []

        # Batch enrich all entities with their EAV attribute values in chunked queries
        entity_attrs = await self._get_entities_attributes_batch(session, entities)

        enriched_rows: list[dict[str, Any]] = []
        for entity in entities:
            row: dict[str, Any] = {
                "entity_name": entity.entity_name,
                "entity_type": entity.entity_type,
            }
            row.update(entity_attrs.get(entity.entity_id, {}))

            # Apply select_fields filter
            if predicate.select_fields:
                row = {k: v for k, v in row.items() if k in predicate.select_fields}

            enriched_rows.append(row)

        return enriched_rows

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

        # Batch fetch attributes for all entities
        entity_attrs = await self._get_entities_attributes_batch(session, entities)

        all_rows: list[dict[str, Any]] = []
        for entity in entities:
            row: dict[str, Any] = {
                "entity_name": entity.entity_name,
                "entity_type": entity.entity_type,
                **entity_attrs.get(entity.entity_id, {}),
            }
            all_rows.append(row)

        # Apply conditions in Python
        filtered_rows = self._apply_conditions(
            all_rows, predicate.conditions, predicate.logical_operator
        )

        # Apply select_fields
        if predicate.select_fields:
            filtered_rows = [
                {k: v for k, v in row.items() if k in predicate.select_fields}
                for row in filtered_rows
            ]

        # Apply order_by
        if predicate.order_by:
            order_field = predicate.order_by
            filtered_rows.sort(key=lambda row: str(row.get(order_field) or ""))

        limit = predicate.limit or 20
        return filtered_rows[:limit]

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

    async def _get_entity_attributes(
        self,
        session: AsyncSession,
        entity: Entity,
    ) -> dict[str, Any]:
        """Fetch all EAV attribute values for an entity as a flat dict."""
        attrs = await self._get_entities_attributes_batch(session, [entity])
        return attrs.get(entity.entity_id, {})

    async def _reconstruct_row(
        self,
        session: AsyncSession,
        entity: Entity,
    ) -> dict[str, Any]:
        """Build a flat dict from an entity and all its EAV values."""
        attr_values = await self._get_entity_attributes(session, entity)
        return {
            "entity_name": entity.entity_name,
            "entity_type": entity.entity_type,
            **attr_values,
        }

    def _apply_conditions(
        self,
        rows: list[dict[str, Any]],
        conditions: list[FilterCondition],
        logical_operator: LogicalOperator,
    ) -> list[dict[str, Any]]:
        """Filter rows in Python based on predicate conditions."""
        if not conditions:
            return rows

        def row_matches(row: dict[str, Any]) -> bool:
            results = [self._check_condition(row, cond) for cond in conditions]
            if logical_operator == LogicalOperator.AND:
                return all(results)
            return any(results)

        return [row for row in rows if row_matches(row)]

    def _check_condition(
        self,
        row: dict[str, Any],
        condition: FilterCondition,
    ) -> bool:
        """Check if a single row satisfies a single condition."""
        row_value = row.get(condition.field)
        condition_value = condition.value

        if row_value is None:
            return False

        try:
            op = condition.operator
            if op == ComparisonOperator.EQ:
                return str(row_value).lower() == str(condition_value).lower()
            elif op == ComparisonOperator.NEQ:
                return str(row_value).lower() != str(condition_value).lower()
            elif op == ComparisonOperator.GT:
                return float(row_value) > float(condition_value)
            elif op == ComparisonOperator.GTE:
                return float(row_value) >= float(condition_value)
            elif op == ComparisonOperator.LT:
                return float(row_value) < float(condition_value)
            elif op == ComparisonOperator.LTE:
                return float(row_value) <= float(condition_value)
            elif op == ComparisonOperator.LIKE:
                pattern = str(condition_value).replace("%", "").lower()
                return pattern in str(row_value).lower()
            elif op == ComparisonOperator.IN:
                values_lower = [str(v).lower() for v in condition_value]
                return str(row_value).lower() in values_lower
        except (ValueError, TypeError):
            return False

        return False

    def _build_clause(self, column: Any, condition: FilterCondition) -> Any:
        """Build a SQLAlchemy WHERE clause for direct column queries."""
        op = condition.operator
        val = condition.value

        if op == ComparisonOperator.EQ:
            return column == val
        elif op == ComparisonOperator.NEQ:
            return column != val
        elif op == ComparisonOperator.GT:
            return column > val
        elif op == ComparisonOperator.GTE:
            return column >= val
        elif op == ComparisonOperator.LT:
            return column < val
        elif op == ComparisonOperator.LTE:
            return column <= val
        elif op == ComparisonOperator.LIKE:
            return column.like(val)
        elif op == ComparisonOperator.IN:
            return column.in_(val)
        return None

    def _extract_value(self, entity_value: EntityValue) -> str | float | bool | None:
        """Return the populated value from an EntityValue row."""
        if entity_value.string_value is not None:
            return entity_value.string_value
        if entity_value.number_value is not None:
            return float(entity_value.number_value)
        if entity_value.boolean_value is not None:
            return entity_value.boolean_value
        if entity_value.text_value is not None:
            return entity_value.text_value
        if entity_value.json_value is not None:
            return entity_value.json_value
        if entity_value.date_value is not None:
            return str(entity_value.date_value)
        return None
