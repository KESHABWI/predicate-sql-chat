"""
Base EAV repository — shared helpers for all repository implementations.

All repositories that read from the EAV schema inherit from BaseEAVRepository
to avoid duplicating _get_entity_attributes, _extract_value, and
_apply_conditions logic.  Each concrete subclass adds its own entity_type
filter and any domain-specific query logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Attribute, Entity, EntityValue
from app.domain.predicates import FilterCondition, LogicalOperator, PredicateExpression
from app.infrastructure.repositories.operator_dispatch import PYTHON_OPERATOR_HANDLERS

logger = get_logger(__name__)


class BaseEAVRepository(ABC):
    """
    Abstract base for all EAV-backed repositories.

    Subclasses implement get_by_predicate() using the shared helpers here.
    """

    @abstractmethod
    async def get_by_predicate(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """Execute a predicate and return matching rows as flat dicts."""
        ...

    # ── Shared helpers ──────────────────────────────────────────────────

    async def _get_entity_attributes(
        self,
        session: AsyncSession,
        entity: Entity,
    ) -> dict[str, Any]:
        """Fetch all EAV attribute values for one entity as a flat dict."""
        result = await session.execute(
            select(EntityValue, Attribute)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .where(EntityValue.entity_id == entity.entity_id)
        )
        rows = result.all()
        return {
            attribute.attribute_name: self._extract_value(entity_value)
            for entity_value, attribute in rows
        }

    async def _reconstruct_row(
        self,
        session: AsyncSession,
        entity: Entity,
    ) -> dict[str, Any]:
        """Build a flat dict from an entity and all its EAV attribute values.

        Exposes entity fields and EAV relations under logical relational aliases
        matching the column metadata so the LLM-generated predicate filters and
        select_fields match perfectly.
        """
        rows = await self._reconstruct_rows(session, [entity])
        return rows[0] if rows else {}

    def _format_entity_row(
        self, entity: Entity, attr_values: dict[str, Any]
    ) -> dict[str, Any]:
        """Format base entity and attributes into a normalized dictionary."""
        row: dict[str, Any] = {
            "entity_id": str(entity.entity_id),
            "entity_name": entity.entity_name,
            "entity_type": entity.entity_type,
            "full_name": entity.entity_name,
            "name": entity.entity_name,
            **attr_values,
        }
        if entity.entity_type == "customer":
            row["customer_id"] = str(entity.entity_id)
        elif entity.entity_type == "account":
            row["account_id"] = str(entity.entity_id)
            if "belongs_to_customer" in attr_values:
                row["customer_id"] = attr_values["belongs_to_customer"]
        elif entity.entity_type == "loan":
            row["loan_id"] = str(entity.entity_id)
            if "belongs_to_account" in attr_values:
                row["account_id"] = attr_values["belongs_to_account"]
        return row

    async def _reconstruct_rows(
        self,
        session: AsyncSession,
        entities: list[Entity],
    ) -> list[dict[str, Any]]:
        """Reconstruct flat rows for multiple entities in batched, chunked queries."""
        if not entities:
            return []

        chunk_size = 500
        entity_ids = [e.entity_id for e in entities]
        entity_attrs: dict[Any, dict[str, Any]] = {e.entity_id: {} for e in entities}

        for i in range(0, len(entity_ids), chunk_size):
            chunk_ids = entity_ids[i : i + chunk_size]
            result = await session.execute(
                select(EntityValue, Attribute)
                .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
                .where(EntityValue.entity_id.in_(chunk_ids))
            )
            for entity_value, attribute in result.all():
                entity_attrs[entity_value.entity_id][attribute.attribute_name] = (
                    self._extract_value(entity_value)
                )

        return [
            self._format_entity_row(entity, entity_attrs.get(entity.entity_id, {}))
            for entity in entities
        ]

    def _apply_conditions(
        self,
        rows: list[dict[str, Any]],
        conditions: list[FilterCondition],
        logical_operator: LogicalOperator,
    ) -> list[dict[str, Any]]:
        """Filter rows in Python using PYTHON_OPERATOR_HANDLERS dispatch table with short-circuit evaluation."""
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

    def _post_process_rows(
        self,
        rows: list[dict[str, Any]],
        predicate: PredicateExpression,
    ) -> list[dict[str, Any]]:
        """Apply select_fields projection, ordering, and limit bounds to filtered rows."""
        result = rows
        if predicate.select_fields:
            result = [
                {k: v for k, v in row.items() if k in predicate.select_fields}
                for row in result
            ]

        if predicate.order_by:
            order_field = predicate.order_by
            result = sorted(result, key=lambda r: str(r.get(order_field) or ""))

        limit = predicate.limit or 20
        return result[:limit]

    def _check_condition(
        self,
        row: dict[str, Any],
        condition: FilterCondition,
    ) -> bool:
        """Evaluate a single condition against a row dict using the dispatch table."""
        row_value = row.get(condition.field)
        if row_value is None:
            return False

        handler = PYTHON_OPERATOR_HANDLERS.get(condition.operator)
        if handler is None:
            logger.warning(
                "unknown_operator_in_python_filter",
                operator=condition.operator,
            )
            return False

        try:
            return handler(row_value, condition.value)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _extract_value(ev: EntityValue) -> str | float | bool | None:
        """Return the populated typed value from an EntityValue row."""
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
