"""
ChatState — the shared state TypedDict for the LangGraph workflow.

Design rules:
  - Every key is declared here; nodes may only read/write declared keys.
  - No node imports this to extend it — modifications require adding a key
    here and updating the relevant node's declared keys.
  - `session` is injected via RunnableConfig["configurable"]["session"] to
    avoid polluting state with I/O handles.
"""

from __future__ import annotations

from typing import Optional
from typing_extensions import TypedDict

from app.domain.predicates import PredicateExpression, QueryResult


class ChatState(TypedDict, total=False):
    """Shared state passed between LangGraph workflow nodes."""

    # Input
    question: str
    session_id: str

    # Populated by load_schema_node
    schema_description: str
    kg_schema: Optional[dict]

    # Populated by parse_predicate_node
    predicate: Optional[PredicateExpression]

    # Populated by execute_query_node
    query_result: Optional[QueryResult]

    # Populated by generate_response_node
    answer: str

    # State tracking for Reflexive Self-Correction
    retry_count: int
    last_error: Optional[str]

    # Set by any node to signal early termination.
    # The router checks this after each node.
    error: Optional[str]
