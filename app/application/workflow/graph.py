"""
LangGraph StateGraph assembly.

build_chat_graph() wires the four nodes into a directed graph with
conditional routing: if any node sets state["error"], the graph routes to
END immediately with the error preserved in state.

The graph is built once (at application startup) and invoked per request.
AsyncSession is passed per-invocation via RunnableConfig["configurable"].

Usage
-----
    graph = build_chat_graph(llm_provider, eav_repo, executor)

    async with session_factory() as session:
        result = await graph.ainvoke(
            {"question": "...", "session_id": "..."},
            config={"configurable": {"session": session}},
        )
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.application.query_executor import QueryExecutorService
from app.application.workflow.nodes import (
    make_execute_query_node,
    make_generate_response_node,
    make_load_schema_node,
    make_parse_predicate_node,
    make_validate_predicate_node,
)
from app.application.workflow.state import ChatState
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.eav_repository import EAVRepository


def _should_continue(state: ChatState) -> str:
    """Conditional edge: route to END if an error has been set."""
    if state.get("error"):
        return "end"
    return "continue"


def build_chat_graph(
    llm_provider: LLMProvider,
    eav_repo: EAVRepository,
    query_executor: QueryExecutorService,
) -> CompiledStateGraph:
    """
    Assemble and compile the chat workflow graph.

    Nodes are wired left-to-right with conditional short-circuiting on error.
    The compiled graph is thread-safe and can be reused across requests.
    """
    graph = StateGraph(ChatState)

    # Register nodes (closures carry their dependencies)
    graph.add_node("load_schema", make_load_schema_node(eav_repo))  # type: ignore[call-overload]
    graph.add_node("parse_predicate", make_parse_predicate_node(llm_provider))  # type: ignore[call-overload]
    graph.add_node("validate_predicate", make_validate_predicate_node())  # type: ignore[call-overload]
    graph.add_node("execute_query", make_execute_query_node(query_executor))  # type: ignore[call-overload]
    graph.add_node("generate_response", make_generate_response_node(llm_provider))  # type: ignore[call-overload]

    # Entry point
    graph.set_entry_point("load_schema")

    # Conditional edges: any node that sets state["error"] routes to END
    for from_node, to_node in [
        ("load_schema", "parse_predicate"),
        ("parse_predicate", "validate_predicate"),
        ("validate_predicate", "execute_query"),
        ("execute_query", "generate_response"),
    ]:
        graph.add_conditional_edges(
            from_node,
            _should_continue,
            {"continue": to_node, "end": END},
        )

    graph.add_edge("generate_response", END)

    return graph.compile()
