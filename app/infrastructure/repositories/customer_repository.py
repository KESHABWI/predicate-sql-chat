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
        entities = list(entity_result.scalars().all())

        all_rows = await self._reconstruct_rows(session, entities)
        filtered = self._apply_conditions(
            all_rows, predicate.conditions, predicate.logical_operator
        )
        result = self._post_process_rows(filtered, predicate)

        logger.info(
            "customer_repository_query_complete",
            total_fetched=len(all_rows),
            after_filter=len(filtered),
            returned=len(result),
        )
        return result
