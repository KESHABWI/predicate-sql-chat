"""
CustomerRepository — handles `table == "customers"` predicate queries.

Fetches all customer entities (entity_type="customer"), reconstructs flat
dicts from EAV attribute values, then applies predicate conditions in Python.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Entity
from app.domain.predicates import PredicateExpression
from app.infrastructure.repositories.base import BaseEAVRepository

logger = get_logger(__name__)
_ENTITY_TYPE = "customer"


class CustomerRepository(BaseEAVRepository):
    """Repository for banking customer entities."""

    async def get_by_predicate(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """
        Fetch all customer entities, reconstruct flat rows from EAV attributes,
        apply predicate conditions in Python, then project select_fields and limit.
        """
        entity_result = await session.execute(
            select(Entity).where(Entity.entity_type == _ENTITY_TYPE)
        )
        entities = entity_result.scalars().all()

        all_rows = [
            await self._reconstruct_row(session, entity)
            for entity in entities
        ]

        filtered = self._apply_conditions(
            all_rows, predicate.conditions, predicate.logical_operator
        )

        if predicate.select_fields:
            filtered = [
                {k: v for k, v in row.items() if k in predicate.select_fields}
                for row in filtered
            ]

        if predicate.order_by:
            filtered.sort(key=lambda r: r.get(predicate.order_by) or "")

        limit = predicate.limit or 20
        result = filtered[:limit]

        logger.info(
            "customer_repository_query_complete",
            total_fetched=len(all_rows),
            after_filter=len(filtered),
            returned=len(result),
        )
        return result
