"""
EAVRepository — schema introspection and metadata queries.

Replaces the old app/services/eav_reader.py with a typed repository that:
  - Reads schema descriptions for the LLM prompt
  - Looks up synonyms, predicates, and interest rates
  - Returns plain dicts (no ORM leakage to callers)
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Attribute, Entity, EntityValue
from app.domain.predicates import PredicateExpression
from app.infrastructure.repositories.base import BaseEAVRepository

logger = get_logger(__name__)


class EAVRepository(BaseEAVRepository):
    """Schema introspection and metadata access over the EAV store."""

    async def get_by_predicate(
        self,
        predicate: PredicateExpression,  # type: ignore[override]
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        # EAVRepository is not used for predicate execution;
        # it is a schema/metadata reader only.
        raise NotImplementedError("Use EntityRepository for predicate execution.")

    async def get_schema_description(
        self,
        session: AsyncSession,
        table_name: str | None = None,
    ) -> str:
        """Build a human-readable schema description for the LLM prompt."""
        if table_name:
            table_names = [table_name]
        else:
            tables = await self.get_entities_by_type(session, "table")
            table_names = [
                t["attributes"].get("table_name", t["entity_name"]) for t in tables
            ]

        lines: list[str] = []
        for tbl in table_names:
            lines.append(f"TABLE: {tbl}")
            columns = await self._get_table_columns(session, tbl)
            if columns:
                lines.append("  COLUMNS:")
                for col in columns:
                    col_name = col.get("column_name", "unknown")
                    data_type = col.get("data_type", "unknown")
                    flags = []
                    if col.get("is_primary_key"):
                        flags.append("primary_key")
                    if col.get("is_foreign_key"):
                        flags.append("foreign_key")
                    if col.get("is_sensitive"):
                        flags.append("SENSITIVE")
                    flag_str = f" [{', '.join(flags)}]" if flags else ""
                    lines.append(f"    - {col_name} ({data_type}){flag_str}")
            lines.append("")

        return "\n".join(lines)

    async def get_entities_by_type(
        self,
        session: AsyncSession,
        entity_type: str,
    ) -> list[dict[str, Any]]:
        """Fetch all entities of a given type with their attributes in a batched query."""
        result = await session.execute(
            select(Entity).where(Entity.entity_type == entity_type)
        )
        entities = list(result.scalars().all())
        if not entities:
            return []

        entity_ids = [e.entity_id for e in entities]
        val_result = await session.execute(
            select(EntityValue, Attribute)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .where(EntityValue.entity_id.in_(entity_ids))
        )
        rows = val_result.all()

        attrs_map: dict[Any, dict[str, Any]] = {e.entity_id: {} for e in entities}
        for entity_value, attribute in rows:
            attrs_map[entity_value.entity_id][attribute.attribute_name] = self._extract_value(entity_value)

        output: list[dict[str, Any]] = []
        for entity in entities:
            output.append(
                {
                    "entity_name": entity.entity_name,
                    "entity_type": entity.entity_type,
                    "attributes": attrs_map.get(entity.entity_id, {}),
                }
            )

        logger.info("entities_fetched", entity_type=entity_type, count=len(output))
        return output

    async def find_synonym(
        self,
        session: AsyncSession,
        term: str,
    ) -> str | None:
        """
        Look up what a natural language term maps to in the synonym table.

        NOTE: This performs 3 sequential DB round-trips (term attr → value → entity).
        Consider caching results at the use-case level for high-traffic scenarios.
        """
        attr_result = await session.execute(
            select(Attribute).where(Attribute.attribute_name == "term")
        )
        term_attr = attr_result.scalar_one_or_none()
        if term_attr is None:
            return None

        value_result = await session.execute(
            select(EntityValue).where(
                EntityValue.attribute_id == term_attr.attribute_id,
                EntityValue.string_value == term.lower(),
            )
        )
        term_value = value_result.scalar_one_or_none()
        if term_value is None:
            return None

        entity = await session.get(Entity, term_value.entity_id)
        if entity is None:
            return None

        return await self._get_single_attribute(session, entity, "maps_to")

    async def _get_table_columns(
        self,
        session: AsyncSession,
        table_name: str,
    ) -> list[dict[str, Any]]:
        """Get all column metadata entities for a given table name in a single query."""
        attr_result = await session.execute(
            select(Attribute).where(Attribute.attribute_name == "column_belongs_to")
        )
        belongs_to_attr = attr_result.scalar_one_or_none()
        if belongs_to_attr is None:
            return []

        value_result = await session.execute(
            select(EntityValue).where(
                EntityValue.attribute_id == belongs_to_attr.attribute_id,
                EntityValue.string_value == table_name,
            )
        )
        column_values = value_result.scalars().all()
        if not column_values:
            return []

        col_entity_ids = [cv.entity_id for cv in column_values]
        entities_result = await session.execute(
            select(Entity).where(
                Entity.entity_id.in_(col_entity_ids),
                Entity.entity_type == "column",
            )
        )
        col_entities = list(entities_result.scalars().all())
        if not col_entities:
            return []

        vals_result = await session.execute(
            select(EntityValue, Attribute)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .where(EntityValue.entity_id.in_([e.entity_id for e in col_entities]))
        )
        all_vals = vals_result.all()

        col_attrs_map: dict[Any, dict[str, Any]] = {e.entity_id: {} for e in col_entities}
        for entity_value, attribute in all_vals:
            col_attrs_map[entity_value.entity_id][attribute.attribute_name] = self._extract_value(entity_value)

        return [col_attrs_map.get(e.entity_id, {}) for e in col_entities]

    async def _get_single_attribute(
        self,
        session: AsyncSession,
        entity: Entity,
        attribute_name: str,
    ) -> str | None:
        """Fetch one specific attribute value for an entity."""
        attr_result = await session.execute(
            select(Attribute).where(Attribute.attribute_name == attribute_name)
        )
        attribute = attr_result.scalar_one_or_none()
        if attribute is None:
            return None

        value_result = await session.execute(
            select(EntityValue).where(
                EntityValue.entity_id == entity.entity_id,
                EntityValue.attribute_id == attribute.attribute_id,
            )
        )
        value = value_result.scalar_one_or_none()
        if value is None:
            return None
        extracted = self._extract_value(value)
        return str(extracted) if extracted is not None else None
