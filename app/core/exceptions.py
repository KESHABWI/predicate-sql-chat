"""Custom exception hierarchy for PredicateLogicSQL.

All application-level exceptions derive from PredicateSQLChatError so callers
can catch the base class when needed, or specific subclasses for targeted handling.
"""


class PredicateSQLChatError(Exception):
    """Base exception for all application errors."""


class PredicateValidationError(PredicateSQLChatError):
    """Raised when a PredicateExpression fails a Specification check."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"Predicate validation failed: {reason}")
        self.reason = reason


class ProviderUnavailableError(PredicateSQLChatError):
    """Raised by an LLM provider when it cannot service the request.

    The FallbackChain catches this to move to the next provider.
    """

    def __init__(
        self,
        provider_name: str,
        cause: Exception | None = None,
    ) -> None:
        msg = f"LLM provider '{provider_name}' is unavailable"
        if cause:
            msg += f": {cause}"
        super().__init__(msg)
        self.provider_name = provider_name
        self.cause = cause


class NoValidProviderError(PredicateSQLChatError):
    """Raised when every provider in the FallbackChain has exhausted."""

    def __init__(self) -> None:
        super().__init__(
            "All LLM providers in the fallback chain failed. "
            "Check provider credentials and connectivity."
        )


class QueryExecutionError(PredicateSQLChatError):
    """Raised when a predicate cannot be translated or executed against the DB."""

    def __init__(self, detail: str, cause: Exception | None = None) -> None:
        msg = f"Query execution error: {detail}"
        if cause:
            msg += f" — caused by: {cause}"
        super().__init__(msg)
        self.detail = detail
        self.cause = cause


class RepositoryError(PredicateSQLChatError):
    """Raised on unexpected database-level errors inside a repository."""

    def __init__(self, detail: str, cause: Exception | None = None) -> None:
        msg = f"Repository error: {detail}"
        if cause:
            msg += f" — caused by: {cause}"
        super().__init__(msg)
        self.detail = detail
        self.cause = cause
