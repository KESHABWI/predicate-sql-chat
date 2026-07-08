"""
EntityRepository — handles `table == "entities"` predicate queries.

Builds SQLAlchemy WHERE clauses using SQL_OPERATOR_HANDLERS (dict dispatch),
then enriches each matched entity row with its EAV attribute values.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Entity
from app.domain.predicates import LogicalOperator, PredicateExpression
from app.infrastructure.repositories.base import BaseEAVRepository
from app.infrastructure.repositories.operator_dispatch import SQL_OPERATOR_HANDLERS

logger = get_logger(__name__)

# Columns that exist directly on the Entity ORM model (not EAV attributes)
_ENTITY_MODEL_COLUMNS: frozenset[str] = frozenset(
    {"entity_id", "entity_name", "entity_type", "description", "created_at"}
)


class EntityRepository(BaseEAVRepository):
    """Repository for direct `entities` table queries with EAV enrichment."""

    async def get_by_predicate(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """
        Build a SQLAlchemy query from the predicate, execute it against the
        entities table, and enrich each row with its EAV attribute values.
        """
        query = select(Entity)
        where_clauses = []

        for condition in predicate.conditions:
            if condition.field not in _ENTITY_MODEL_COLUMNS:
                continue  # non-model fields are ignored at SQL level (EAV enrichment handles them)

            column = getattr(Entity, condition.field, None)
            if column is None:
                continue

            handler = SQL_OPERATOR_HANDLERS.get(condition.operator)
            if handler is None:
                logger.warning(
                    "unknown_sql_operator",
                    operator=condition.operator,
                    field=condition.field,
                )
                continue

            where_clauses.append(handler(column, condition.value))

        if where_clauses:
            combiner = (
                and_ if predicate.logical_operator == LogicalOperator.AND else or_
            )
            query = query.where(combiner(*where_clauses))

        limit = predicate.limit or 20
        query = query.limit(limit)

        result = await session.execute(query)
        entities = result.scalars().all()

        enriched_rows: list[dict[str, Any]] = []
        for entity in entities:
            row: dict[str, Any] = {
                "entity_name": entity.entity_name,
                "entity_type": entity.entity_type,
            }
            attr_values = await self._get_entity_attributes(session, entity)
            row.update(attr_values)

            if predicate.select_fields:
                row = {k: v for k, v in row.items() if k in predicate.select_fields}

            enriched_rows.append(row)

        logger.info(
            "entity_repository_query_complete",
            row_count=len(enriched_rows),
        )
        return enriched_rows
