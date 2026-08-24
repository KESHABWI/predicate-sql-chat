"""Structured logging setup using structlog."""

import logging

import structlog

from app.core.config import get_settings


def setup_logging() -> None:
    """
    Configure structlog.
    Development: colored console output.
    Production: JSON output.
    """
    settings = get_settings()
    is_development = settings.app_env == "development"

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    processors: list[structlog.types.Processor]
    if is_development:
        processors = shared_processors + [structlog.dev.ConsoleRenderer()]
    else:
        processors = shared_processors + [structlog.processors.JSONRenderer()]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO)
    )

    # Silence noisy third-party loggers
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a named structlog logger."""
    return structlog.get_logger(name)


def bind_request_context(
    session_id: str,
    question_preview: str = "",
) -> None:
    """
    Bind correlation identifiers to the structlog context-var store.

    Call this at the API/workflow boundary so every subsequent log line
    within the same async task automatically includes session_id and a
    truncated question preview without callers having to pass them manually.

    Pair with clear_request_context() in a finally block to avoid leaking
    context between requests.
    """
    structlog.contextvars.bind_contextvars(
        session_id=session_id,
        question_preview=question_preview[:80] if question_preview else "",
    )


def clear_request_context() -> None:
    """Clear all structlog context-var bindings for the current async task."""
    structlog.contextvars.clear_contextvars()
