"""API endpoint for database schema introspection and logical entity row counts."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RepositoryError
from app.core.security import verify_api_key
from app.db.base import get_async_session
from app.db.models.eav import Entity
from app.infrastructure.repositories.eav_repository import EAVRepository

router = APIRouter(
    prefix="/schema",
    tags=["Schema Introspection"],
    dependencies=[Depends(verify_api_key)],
)
eav_repo = EAVRepository()


# ── Pydantic Schemas ───────────────────────────────────────────────────────


class ColumnMetadata(BaseModel):
    column_name: str
    data_type: str
    is_primary_key: bool
    is_foreign_key: bool
    is_sensitive: bool


class TableMetadata(BaseModel):
    table_name: str
    entity_type: str
    row_count: int
    columns: list[ColumnMetadata]


class SchemaIntrospectionResponse(BaseModel):
    tables: list[TableMetadata]
    raw_schema_text: str


# ── API Routes ─────────────────────────────────────────────────────────────


@router.get("", response_model=SchemaIntrospectionResponse)
async def get_db_schema_metadata(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> SchemaIntrospectionResponse:
    """
    Return EAV schema tables with column metadata and live row counts.
    """
    try:
        raw_schema_text = await eav_repo.get_schema_description(session)
        table_entities = await eav_repo.get_entities_by_type(session, "table")

        entity_type_map = {
            "customers": "customer",
            "accounts": "account",
            "loans": "loan",
        }

        tables: list[TableMetadata] = []
        for entity in table_entities:
            tbl_name = entity["attributes"].get("table_name", entity["entity_name"])
            target_entity_type = entity_type_map.get(tbl_name, tbl_name)

            count_stmt = select(func.count(Entity.entity_id)).where(
                Entity.entity_type == target_entity_type
            )
            row_count = (await session.execute(count_stmt)).scalar() or 0

            columns_data = await eav_repo._get_table_columns(session, tbl_name)
            columns = [
                ColumnMetadata(
                    column_name=col.get("column_name", "unknown"),
                    data_type=col.get("data_type", "unknown"),
                    is_primary_key=bool(col.get("is_primary_key", False)),
                    is_foreign_key=bool(col.get("is_foreign_key", False)),
                    is_sensitive=bool(col.get("is_sensitive", False)),
                )
                for col in columns_data
            ]

            tables.append(
                TableMetadata(
                    table_name=tbl_name,
                    entity_type=target_entity_type,
                    row_count=row_count,
                    columns=columns,
                )
            )

        return SchemaIntrospectionResponse(
            tables=tables, raw_schema_text=raw_schema_text
        )

    except (RepositoryError, SQLAlchemyError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load schema introspection: {exc}",
        ) from exc
