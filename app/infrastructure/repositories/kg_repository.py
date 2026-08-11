"""
KnowledgeGraphRepository — multi-hop graph path traversal and aggregate execution engine over EAV.

This repository enables Graph RAG queries and multi-hop relationship traversals (e.g. Customer -> Account -> Loan)
while strictly respecting zero raw SQL security guarantees.
"""

from __future__ import annotations

from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Entity
from app.domain.predicates import (
    AggregateFunction,
    GraphTraversal,
    PredicateExpression,
)
from app.infrastructure.repositories.base import BaseEAVRepository

logger = get_logger(__name__)


class KnowledgeGraphRepository(BaseEAVRepository):
    """Executes multi-hop graph path traversals and aggregate logic over EAV dataset."""

    async def get_by_predicate(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """Execute a graph traversal predicate or multi-table join against EAV."""
        logger.info(
            "kg_repository_execution_started",
            table=predicate.table,
            has_graph_path=bool(predicate.graph_path),
            has_aggregate=bool(predicate.aggregate),
        )

        if predicate.graph_path:
            rows = await self._execute_graph_path(predicate.graph_path, session)
        else:
            # Fallback to fetching entities of the target table type
            result = await session.execute(
                select(Entity).where(Entity.entity_type == predicate.table)
            )
            entities = result.scalars().all()
            rows = [await self._reconstruct_row(session, e) for e in entities]

        # Filter by top-level conditions if specified
        if predicate.conditions:
            rows = self._apply_conditions(
                rows, predicate.conditions, predicate.logical_operator
            )

        # Process aggregate operations if specified
        if predicate.aggregate:
            rows = self._apply_aggregate(rows, predicate)

        # Apply sorting, field selection, limit
        if predicate.order_by and not predicate.aggregate:
            reverse = predicate.order_by.startswith("-")
            field = predicate.order_by.lstrip("-")
            rows = sorted(
                rows,
                key=lambda r: r.get(field) or 0,
                reverse=reverse,
            )

        if predicate.select_fields and not predicate.aggregate:
            rows = [
                {k: v for k, v in row.items() if k in predicate.select_fields}
                for row in rows
            ]

        if predicate.limit and not predicate.aggregate:
            rows = rows[: predicate.limit]

        return rows

    async def _execute_graph_path(
        self,
        graph_path: list[GraphTraversal],
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        """Traverse a multi-hop entity graph path (e.g. customer -> account -> loan)."""
        if not graph_path:
            return []

        first_hop = graph_path[0]
        start_types = {first_hop.source_entity, first_hop.source_entity.rstrip("s")}
        start_result = await session.execute(
            select(Entity).where(Entity.entity_type.in_(start_types))
        )
        current_entities = start_result.scalars().all()

        current_rows = [
            await self._reconstruct_row(session, e) for e in current_entities
        ]
        if first_hop.conditions:
            current_rows = self._apply_conditions(
                current_rows, first_hop.conditions, first_hop.conditions[0].operator if hasattr(first_hop.conditions[0], 'operator') else None  # type: ignore
            )

        # Traverse each hop
        for hop in graph_path:
            next_rows: list[dict[str, Any]] = []
            target_types = {hop.target_entity, hop.target_entity.rstrip("s")}
            target_result = await session.execute(
                select(Entity).where(Entity.entity_type.in_(target_types))
            )
            target_entities = target_result.scalars().all()
            target_rows = [
                await self._reconstruct_row(session, e) for e in target_entities
            ]

            # Match relationships (e.g. belongs_to_customer, belongs_to_account, customer_id)
            for src in current_rows:
                for tgt in target_rows:
                    if self._is_connected(src, tgt, hop.relationship):
                        merged_row = {**src}
                        for k, v in tgt.items():
                            if k not in merged_row or merged_row[k] is None:
                                merged_row[k] = v
                            else:
                                merged_row[f"{hop.target_entity}_{k}"] = v
                        next_rows.append(merged_row)

            current_rows = next_rows

        return current_rows

    def _is_connected(
        self,
        src: dict[str, Any],
        tgt: dict[str, Any],
        relationship: str,
    ) -> bool:
        """Check if source and target entity dicts are connected by relationship or foreign keys."""
        if src.get("customer_id") and tgt.get("customer_id") and src["customer_id"] == tgt["customer_id"]:
            return True
        if src.get("account_id") and tgt.get("account_id") and src["account_id"] == tgt["account_id"]:
            return True
        if src.get("belongs_to_customer") and tgt.get("customer_id") and src["belongs_to_customer"] == tgt["customer_id"]:
            return True
        if tgt.get("belongs_to_customer") and src.get("customer_id") and tgt["belongs_to_customer"] == src["customer_id"]:
            return True
        if tgt.get("belongs_to_customer") and (tgt["belongs_to_customer"] == src.get("full_name") or tgt["belongs_to_customer"] == src.get("entity_name")):
            return True
        if src.get("belongs_to_customer") and (src["belongs_to_customer"] == tgt.get("full_name") or src["belongs_to_customer"] == tgt.get("entity_name")):
            return True
        if src.get("belongs_to_account") and tgt.get("account_id") and src["belongs_to_account"] == tgt["account_id"]:
            return True
        if tgt.get("belongs_to_account") and src.get("account_id") and tgt["belongs_to_account"] == src["account_id"]:
            return True
        return False

    def _apply_aggregate(
        self,
        rows: list[dict[str, Any]],
        predicate: PredicateExpression,
    ) -> list[dict[str, Any]]:
        """Compute aggregate expressions over matching rows (COUNT, SUM, AVG, MIN, MAX)."""
        agg = predicate.aggregate
        if agg is None:
            return rows

        alias = agg.alias or f"{agg.function.value}_{agg.field}"
        field_vals = [
            r.get(agg.field) for r in rows if r.get(agg.field) is not None
        ]

        if agg.function == AggregateFunction.COUNT:
            val = len(rows) if agg.field in ("*", "entity_id") else len(field_vals)
        elif agg.function == AggregateFunction.SUM:
            numeric_vals = [float(v) for v in field_vals if isinstance(v, (int, float))]
            val = sum(numeric_vals) if numeric_vals else 0.0
        elif agg.function == AggregateFunction.AVG:
            numeric_vals = [float(v) for v in field_vals if isinstance(v, (int, float))]
            val = sum(numeric_vals) / len(numeric_vals) if numeric_vals else 0.0
        elif agg.function == AggregateFunction.MIN:
            numeric_vals = [float(v) for v in field_vals if isinstance(v, (int, float))]
            val = min(numeric_vals) if numeric_vals else 0.0
        elif agg.function == AggregateFunction.MAX:
            numeric_vals = [float(v) for v in field_vals if isinstance(v, (int, float))]
            val = max(numeric_vals) if numeric_vals else 0.0
        else:
            val = 0

        result_row = {
            "table": predicate.table,
            "aggregate_function": agg.function.value,
            "aggregate_field": agg.field,
            alias: round(val, 2) if isinstance(val, float) else val,
            "row_count": len(rows),
        }

        return [result_row]
