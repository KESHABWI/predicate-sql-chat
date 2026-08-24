"""Service for reading and querying the EAV database."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Attribute, Entity, EntityValue

logger = get_logger(__name__)


class EAVReader:
    """
    Reads data from the EAV database.
    All methods return plain dicts so they are easy to pass to the LLM.
    """

    async def get_entity_with_attributes(
        self,
        session: AsyncSession,
        entity_name: str,
        entity_type: str | None = None,
    ) -> dict | None:
        """Fetch one entity and all its attribute values."""
        query = select(Entity).where(Entity.entity_name == entity_name)
        if entity_type:
            query = query.where(Entity.entity_type == entity_type)

        result = await session.execute(query)
        entity = result.scalar_one_or_none()
        if entity is None:
            return None

        attributes = await self._get_attribute_values(session, entity)
        return {
            "entity_name": entity.entity_name,
            "entity_type": entity.entity_type,
            "description": entity.description,
            "attributes": attributes,
        }

    async def get_entities_by_type(
        self,
        session: AsyncSession,
        entity_type: str,
    ) -> list[dict]:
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

        attrs_map: dict = {e.entity_id: {} for e in entities}
        for entity_value, attribute in rows:
            attrs_map[entity_value.entity_id][attribute.attribute_name] = self._extract_value(entity_value)

        output = []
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

    async def get_attribute_value(
        self,
        session: AsyncSession,
        entity_name: str,
        attribute_name: str,
    ) -> str | float | bool | None:
        """Get one specific attribute value for one entity."""
        entity_result = await session.execute(
            select(Entity).where(Entity.entity_name == entity_name)
        )
        entity = entity_result.scalar_one_or_none()
        if entity is None:
            return None

        attribute_result = await session.execute(
            select(Attribute).where(Attribute.attribute_name == attribute_name)
        )
        attribute = attribute_result.scalar_one_or_none()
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

        return self._extract_value(value)

    async def get_table_columns(
        self,
        session: AsyncSession,
        table_name: str,
    ) -> list[dict]:
        """Get all columns for a given table name in a single batched query."""
        stmt = (
            select(EntityValue, Attribute, Entity.entity_id)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .join(Entity, Entity.entity_id == EntityValue.entity_id)
            .where(
                Entity.entity_type == "column",
                Entity.entity_id.in_(
                    select(EntityValue.entity_id)
                    .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
                    .where(
                        Attribute.attribute_name == "column_belongs_to",
                        EntityValue.string_value == table_name,
                    )
                ),
            )
        )
        vals_result = await session.execute(stmt)
        all_vals = vals_result.all()

        col_attrs_map: dict = {}
        for entity_value, attribute, entity_id in all_vals:
            if entity_id not in col_attrs_map:
                col_attrs_map[entity_id] = {}
            col_attrs_map[entity_id][attribute.attribute_name] = self._extract_value(entity_value)

        columns = list(col_attrs_map.values())
        logger.info("columns_fetched", table_name=table_name, count=len(columns))
        return columns

    async def get_schema_description(
        self,
        session: AsyncSession,
        table_name: str | None = None,
    ) -> str:
        """Build a human-readable schema description from EAV data."""
        if table_name:
            table_names = [table_name]
        else:
            tables = await self.get_entities_by_type(session, "table")
            table_names = [
                t["attributes"].get("table_name", t["entity_name"]) for t in tables
            ]

        lines = []
        for tbl in table_names:
            lines.append(f"TABLE: {tbl}")
            columns = await self.get_table_columns(session, tbl)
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

    async def find_synonym(
        self,
        session: AsyncSession,
        term: str,
    ) -> str | None:
        """Look up what a natural language term maps to."""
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
        val = await self.get_attribute_value(session, entity.entity_name, "maps_to")
        return str(val) if val is not None else None

    async def get_predicate(
        self,
        session: AsyncSession,
        predicate_name: str,
    ) -> dict | None:
        """Fetch a predicate definition by name."""
        return await self.get_entity_with_attributes(
            session, predicate_name, entity_type="predicate"
        )

    async def get_interest_rates(
        self,
        session: AsyncSession,
    ) -> list[dict]:
        """Fetch all interest rate entities."""
        return await self.get_entities_by_type(session, "interest_rate")

    async def _get_attribute_values(
        self,
        session: AsyncSession,
        entity: Entity,
    ) -> dict:
        """Fetch all attribute values for an entity as a flat dict."""
        value_result = await session.execute(
            select(EntityValue, Attribute)
            .join(Attribute, EntityValue.attribute_id == Attribute.attribute_id)
            .where(EntityValue.entity_id == entity.entity_id)
        )
        rows = value_result.all()

        attributes: dict = {}
        for entity_value, attribute in rows:
            attributes[attribute.attribute_name] = self._extract_value(entity_value)

        return attributes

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
