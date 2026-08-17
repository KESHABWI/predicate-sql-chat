"""
QueryExecutorService — translates PredicateExpression into database rows.

Design
------
The TABLE_REPOSITORY_MAP dispatches to the correct repository based on
predicate.table — no if/elif chains.  Adding support for a new table means
adding one entry to the map and implementing a repository.

This layer sits between Application (use cases) and Infrastructure (repositories).
It knows about the predicate structure (domain) and the repository interface
(infrastructure), but has no knowledge of LLMs, FastAPI, or HTTP.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import QueryExecutionError
from app.core.logging import get_logger
from app.domain.predicates import PredicateExpression, QueryResult
from app.domain.specifications import PREDICATE_VALID_SPEC
from app.infrastructure.repositories.account_repository import AccountRepository
from app.infrastructure.repositories.base import BaseEAVRepository
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.entity_repository import EntityRepository
from app.infrastructure.repositories.loan_repository import LoanRepository
from app.infrastructure.repositories.kg_repository import KnowledgeGraphRepository

logger = get_logger(__name__)

# Dispatch map: predicate.table → repository instance.
# To add a new table, add one entry here + create the repository.
_TABLE_REPOSITORY_MAP: dict[str, BaseEAVRepository] = {
    "entities": EntityRepository(),
    "accounts": AccountRepository(),
    "customers": CustomerRepository(),
    "loans": LoanRepository(),
    "graph": KnowledgeGraphRepository(),
}


class QueryExecutorService:
    """
    Validates predicates via the Specification pattern and dispatches
    execution to the correct repository — no if/elif chains.
    """

    def __init__(self, repositories: dict[str, BaseEAVRepository] | None = None) -> None:
        self._repositories = repositories or {
            "entities": EntityRepository(),
            "accounts": AccountRepository(),
            "customers": CustomerRepository(),
            "loans": LoanRepository(),
            "graph": KnowledgeGraphRepository(),
        }
        self._kg_repo = self._repositories.get("graph") or KnowledgeGraphRepository()

    async def execute(
        self,
        predicate: PredicateExpression,
        session: AsyncSession,
    ) -> QueryResult:
        """
        Validate the predicate, look up the correct repository by table name,
        execute the query, and return a QueryResult.

        Raises
        ------
        QueryExecutionError
            If the predicate fails validation or the table is unknown.
        """
        logger.info(
            "query_execution_started",
            table=predicate.table,
            condition_count=len(predicate.conditions),
            limit=predicate.limit,
        )

        # Validate with Specification pattern before any DB access
        if not PREDICATE_VALID_SPEC.is_satisfied_by(predicate):
            reason = PREDICATE_VALID_SPEC.reason(predicate)
            raise QueryExecutionError(f"Invalid predicate: {reason}")

        if predicate.graph_path:
            repo = self._repositories.get("graph")
        else:
            repo = self._repositories.get(predicate.table)

        if repo is None:
            raise QueryExecutionError(
                f"No repository registered for table '{predicate.table}'. "
                f"Known tables: {sorted(self._repositories)}"
            )

        try:
            rows = await repo.get_by_predicate(predicate, session)
            if predicate.aggregate and not isinstance(repo, KnowledgeGraphRepository):
                rows = self._kg_repo._apply_aggregate(rows, predicate)
        except Exception as exc:
            raise QueryExecutionError(
                f"Repository failed for table '{predicate.table}'",
                cause=exc,
            ) from exc

        result = QueryResult(rows=rows, row_count=len(rows))

        logger.info(
            "query_execution_completed",
            table=predicate.table,
            row_count=result.row_count,
        )
        return result
