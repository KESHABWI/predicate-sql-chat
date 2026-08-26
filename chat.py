# chat.py
"""Terminal Chat Application for Predicate SQL Chatbot."""

from __future__ import annotations

import asyncio
import time
from typing import Any
import uuid

from app.application.query_executor import QueryExecutorService
from app.application.use_cases import ChatUseCase
from app.db.base import async_session_factory
from app.infrastructure.llm.fallback_chain import build_fallback_chain
from app.infrastructure.repositories.eav_repository import EAVRepository

# Initialize Use Case and dependencies
llm_provider = build_fallback_chain()
eav_repo = EAVRepository()
query_executor = QueryExecutorService()
chat_use_case = ChatUseCase(
    llm_provider=llm_provider,
    eav_repo=eav_repo,
    query_executor=query_executor,
)


def _print_result(result: Any, start_time: float) -> None:
    """Format and display chat response and metadata in terminal."""
    if result.error:
        print(f"\n❌ Error: {result.error}")
        print("-" * 60)
        return

    if result.predicate_used:
        print("\nPredicate:")
        print(result.predicate_used)

    print("\nBot:", result.answer)

    if result.query_result is not None:
        print(f"\nRows returned: {result.query_result.row_count}")

    processing_time = (time.perf_counter() - start_time) * 1000
    print(f"Processing time: {processing_time:.2f} ms")
    print("-" * 60)


async def chat_loop() -> None:
    session_id = str(uuid.uuid4())

    print("=" * 60)
    print("🏦 Predicate SQL Banking Chatbot")
    print("Type 'exit' to quit")
    print("=" * 60)

    async with async_session_factory() as session:
        print("\n✅ Database schema ready\n")

        while True:
            raw_input = await asyncio.to_thread(input, "You: ")
            question = raw_input.strip()

            if question.lower() in ["exit", "quit"]:
                print("\nGoodbye 👋")
                break

            if not question:
                continue

            start_time = time.perf_counter()

            try:
                result = await chat_use_case.handle(
                    question=question,
                    session=session,
                    session_id=session_id,
                )
                _print_result(result, start_time)
            except (RuntimeError, ValueError, TypeError, KeyError, TimeoutError, OSError) as e:
                print("\n❌ Error:", str(e))
                print("-" * 60)


if __name__ == "__main__":
    asyncio.run(chat_loop())
