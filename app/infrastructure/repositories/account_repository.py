"""
AccountRepository — handles `table == "accounts"` predicate queries.

Fetches all account entities (entity_type="account"), reconstructs flat
dicts from EAV attribute values, then applies predicate conditions in Python
(EAV tradeoff: filtering cannot be done at SQL level for dynamic attributes).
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
_ENTITY_TYPE = "account"


class AccountRepository(BaseEAVRepository):
    """Repository for banking account entities."""

    async def get_by_predicate(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """
        Fetch all account entities, reconstruct flat rows from EAV attributes,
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
            "account_repository_query_complete",
            total_fetched=len(all_rows),
            after_filter=len(filtered),
            returned=len(result),
        )
        return result
