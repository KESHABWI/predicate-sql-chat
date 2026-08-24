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
        attr_values = await self._get_entity_attributes(session, entity)

        row = {
            "entity_id": str(entity.entity_id),
            "entity_name": entity.entity_name,
            "entity_type": entity.entity_type,
            # Common display name aliases
            "full_name": entity.entity_name,
            "name": entity.entity_name,
            **attr_values,
        }

        # Add primary key and foreign key aliases based on entity type
        if entity.entity_type == "customer":
            row["customer_id"] = str(entity.entity_id)
        elif entity.entity_type == "account":
            row["account_id"] = str(entity.entity_id)
            # Alias foreign key: belongs_to_customer -> customer_id
            if "belongs_to_customer" in attr_values:
                row["customer_id"] = attr_values["belongs_to_customer"]
        elif entity.entity_type == "loan":
            row["loan_id"] = str(entity.entity_id)
            # Alias foreign key: belongs_to_account -> account_id
            if "belongs_to_account" in attr_values:
                row["account_id"] = attr_values["belongs_to_account"]

        return row

    async def _reconstruct_rows(
        self,
        session: AsyncSession,
        entities: list[Entity],
    ) -> list[dict[str, Any]]:
        """Reconstruct flat rows for multiple entities in a single batch query."""
        if not entities:
            return []

        entity_ids = [e.entity_id for e in entities]
        result = await session.execute(
            select(EntityValue, Attribute)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .where(EntityValue.entity_id.in_(entity_ids))
        )
        rows = result.all()

        entity_attrs: dict[Any, dict[str, Any]] = {e.entity_id: {} for e in entities}
        for entity_value, attribute in rows:
            entity_attrs[entity_value.entity_id][attribute.attribute_name] = self._extract_value(entity_value)

        reconstructed: list[dict[str, Any]] = []
        for entity in entities:
            attr_values = entity_attrs.get(entity.entity_id, {})
            row = {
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
            reconstructed.append(row)

        return reconstructed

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
    def _extract_value(entity_value: EntityValue) -> str | float | bool | None:
        """Return the populated typed value from an EntityValue row."""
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
