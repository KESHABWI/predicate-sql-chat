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
    make_reflect_and_retry_node,
    make_validate_predicate_node,
)
from app.application.workflow.state import ChatState
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.eav_repository import EAVRepository


def _should_continue(state: ChatState) -> str:
    """Conditional edge: route to END if an explicit fatal error has been set."""
    if state.get("error"):
        return "end"
    return "continue"


def _check_execution_retry(state: ChatState) -> str:
    """Conditional edge after validation/execution: retry via self-correction if error occurred and retries left."""
    if state.get("error"):
        return "end"
    if state.get("last_error") and state.get("retry_count", 0) < 2:
        return "retry"
    return "continue"


def build_chat_graph(
    llm_provider: LLMProvider,
    eav_repo: EAVRepository,
    query_executor: QueryExecutorService,
) -> CompiledStateGraph:
    """
    Assemble and compile the chat workflow graph.

    Supports Reflexive Self-Correction: validation/execution errors trigger up to 2 retries.
    """
    graph = StateGraph(ChatState)

    # Register nodes (closures carry their dependencies)
    graph.add_node("load_schema", make_load_schema_node(eav_repo))
    graph.add_node("parse_predicate", make_parse_predicate_node(llm_provider))
    graph.add_node("validate_predicate", make_validate_predicate_node())
    graph.add_node("execute_query", make_execute_query_node(query_executor))
    graph.add_node("reflect_and_retry", make_reflect_and_retry_node())
    graph.add_node("generate_response", make_generate_response_node(llm_provider))

    # Entry point
    graph.set_entry_point("load_schema")

    graph.add_conditional_edges(
        "load_schema",
        _should_continue,
        {"continue": "parse_predicate", "end": END},
    )

    graph.add_conditional_edges(
        "parse_predicate",
        _should_continue,
        {"continue": "validate_predicate", "end": END},
    )

    graph.add_conditional_edges(
        "validate_predicate",
        _check_execution_retry,
        {"continue": "execute_query", "retry": "reflect_and_retry", "end": END},
    )

    graph.add_conditional_edges(
        "execute_query",
        _check_execution_retry,
        {"continue": "generate_response", "retry": "reflect_and_retry", "end": END},
    )

    graph.add_edge("reflect_and_retry", "parse_predicate")
    graph.add_edge("generate_response", END)

    return graph.compile()
