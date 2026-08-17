"""Pure EAV database models for the NL → Predicate → SQL system."""

import uuid
from datetime import datetime
from sqlalchemy import (
    String,
    Text,
    Numeric,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Entity(Base):
    """
    Every 'thing' in the system is an entity.

    Examples:
        entity_type=bank         → NovBank International
        entity_type=branch       → Downtown Branch
        entity_type=customer     → Sarah Mitchell
        entity_type=account      → ACC-0001001
        entity_type=loan         → LN-0002001
        entity_type=table        → customers (DB table metadata)
        entity_type=column       → customer_id (DB column metadata)
        entity_type=relationship → accounts → customers join
        entity_type=predicate    → InterestRate(HomeLoan, x)
        entity_type=sql_template → SELECT ... FROM loans WHERE ...
        entity_type=synonym      → "loan" maps to LoanProduct
        entity_type=intent       → check_balance, list_transactions
    """

    __tablename__ = "entities"

    entity_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    # Human readable name
    # e.g. "customers", "Sarah Mitchell", "InterestRate"
    entity_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    # Category of entity — drives how the system interprets it
    # values: bank | branch | customer | account | loan |
    #         table | column | relationship | predicate |
    #         sql_template | synonym | intent | interest_rate
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # All attribute values attached to this entity
    values: Mapped[list["EntityValue"]] = relationship(
        "EntityValue",
        back_populates="entity",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("ix_entities_type_name", "entity_type", "entity_name"),)

    def __repr__(self) -> str:
        return f"<Entity type={self.entity_type} name={self.entity_name}>"


class Attribute(Base):
    """
    Defines what properties an entity can have.

    Examples:
        name="interest_rate"   data_type="number"
        name="swift_code"      data_type="string"
        name="is_active"       data_type="boolean"
        name="opened_at"       data_type="date"
        name="belongs_to"      data_type="string"  ← FK reference by name
        name="sql_template"    data_type="text"
        name="maps_to"         data_type="string"
        name="expression"      data_type="text"
    """

    __tablename__ = "attributes"

    attribute_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    attribute_name: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    # Which column in entity_values stores this attribute
    # values: string | number | boolean | date | json | text
    data_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # All values recorded for this attribute
    values: Mapped[list["EntityValue"]] = relationship(
        "EntityValue",
        back_populates="attribute",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Attribute name={self.attribute_name} type={self.data_type}>"


class EntityValue(Base):
    """
    The value of one attribute on one entity.

    Each row answers: 'What is the [attribute] of [entity]?'

    Only ONE value column is populated per row.
    Which column depends on the attribute's data_type:
        data_type=string  → string_value
        data_type=text    → text_value
        data_type=number  → number_value
        data_type=boolean → boolean_value
        data_type=date    → date_value
        data_type=json    → json_value

    Examples:
        entity=NovBank  attribute=swift_code      string_value="NOVBUS33XXX"
        entity=HomeLoan attribute=interest_rate   number_value=6.75
        entity=Sarah    attribute=is_active       boolean_value=True
        entity=accounts attribute=schema_name     string_value="public"
        entity=HomeLoan attribute=sql_template    text_value="SELECT ..."
    """

    __tablename__ = "entity_values"

    value_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entities.entity_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attribute_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attributes.attribute_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Only one of these is populated per row
    string_value: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    text_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    number_value: Mapped[float | None] = mapped_column(Numeric(20, 6), nullable=True)
    boolean_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    date_value: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # For complex structured data (lists, nested objects)
    json_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        # Stored as JSON string — parse with json.loads()
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    entity: Mapped["Entity"] = relationship("Entity", back_populates="values")
    attribute: Mapped["Attribute"] = relationship("Attribute", back_populates="values")

    __table_args__ = (
        # One value per entity-attribute pair
        UniqueConstraint(
            "entity_id",
            "attribute_id",
            name="uq_entity_attribute",
        ),
        # Fast lookup: give me all attributes of entity X
        Index("ix_ev_entity_id", "entity_id"),
        # Fast lookup: give me all entities with attribute Y
        Index("ix_ev_attribute_id", "attribute_id"),
        # Fast search by string value
        Index("ix_ev_string_value", "string_value"),
        # Fast search by number range
        Index("ix_ev_number_value", "number_value"),
        # Composite lookup indexes
        Index("ix_ev_attr_string_val", "attribute_id", "string_value"),
        Index("ix_ev_attr_number_val", "attribute_id", "number_value"),
        Index("ix_ev_entity_attribute", "entity_id", "attribute_id"),
    )

    def __repr__(self) -> str:
        populated_value = (
            self.string_value
            or self.text_value
            or self.number_value
            or self.boolean_value
            or self.date_value
            or self.json_value
        )
        return f"<EntityValue entity_id={self.entity_id} value={populated_value}>"
