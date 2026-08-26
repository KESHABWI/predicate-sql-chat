"""FastAPI backend API client for the Streamlit UI application."""

from __future__ import annotations

import json
import os
import types
from collections.abc import Generator
from typing import Any, Self

import httpx

# Load backend URL from environment, fallback to localhost:8000
BACKEND_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000/api/v1")
API_KEY = os.getenv("API_KEY", "")


class APIClientError(Exception):
    """Base exception for backend API client operations."""


class APIConnectionError(APIClientError):
    """Raised when the backend API is unreachable or connection fails."""


class APIResponseError(APIClientError):
    """Raised when the API returns a non-2xx status code."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"API Error [{status_code}]: {detail}")
        self.status_code = status_code
        self.detail = detail


class APIClient:
    """Consolidates all networking logic to communicate with the FastAPI backend."""

    def __init__(self, base_url: str = BACKEND_URL, api_key: str = API_KEY) -> None:
        self.base_url = base_url.rstrip("/")
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key
        self._client = httpx.Client(timeout=10.0, headers=headers)

    def close(self) -> None:
        """Close the underlying HTTP client session."""
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: types.TracebackType | None,
    ) -> None:
        self.close()

    def check_health(self) -> bool:
        """Verify if the backend service is up and running."""
        try:
            # Short timeout for healthcheck
            response = self._client.get(
                f"{self.base_url.replace('/api/v1', '')}/health", timeout=2.0
            )
            return response.status_code == 200
        except httpx.RequestError:
            return False


    def list_sessions(self) -> list[dict[str, Any]]:
        """List all chat sessions."""
        try:
            response = self._client.get(f"{self.base_url}/chats")
            if response.status_code != 200:
                raise APIResponseError(response.status_code, response.text)
            return response.json()
        except httpx.RequestError as exc:
            raise APIConnectionError(
                "Unable to reach the server. Please check connection."
            ) from exc

    def create_session(self, session_id: str, title: str) -> dict[str, Any]:
        """Create a new chat session."""
        try:
            payload = {"session_id": session_id, "title": title}
            response = self._client.post(f"{self.base_url}/chats", json=payload)
            if response.status_code != 201:
                raise APIResponseError(response.status_code, response.text)
            return response.json()
        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to reach the server.") from exc

    def rename_session(self, session_id: str, title: str) -> None:
        """Rename an existing chat session."""
        try:
            payload = {"title": title}
            response = self._client.put(
                f"{self.base_url}/chats/{session_id}", json=payload
            )
            if response.status_code != 204:
                raise APIResponseError(response.status_code, response.text)
        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to reach the server.") from exc

    def delete_session(self, session_id: str) -> None:
        """Delete a chat session."""
        try:
            response = self._client.delete(f"{self.base_url}/chats/{session_id}")
            if response.status_code != 204:
                raise APIResponseError(response.status_code, response.text)
        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to reach the server.") from exc

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        """Fetch all messages for a session."""
        try:
            response = self._client.get(
                f"{self.base_url}/chats/{session_id}/messages"
            )
            if response.status_code != 200:
                raise APIResponseError(response.status_code, response.text)
            return response.json()
        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to reach the server.") from exc

    def get_schema(self) -> dict[str, Any]:
        """Fetch EAV database schema metadata."""
        try:
            response = self._client.get(f"{self.base_url}/schema")
            if response.status_code != 200:
                raise APIResponseError(response.status_code, response.text)
            return response.json()
        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to reach the server.") from exc

    def stream_chat(
        self,
        session_id: str,
        question: str,
    ) -> Generator[dict[str, Any]]:
        """
        Send question to streaming endpoint and yield parsed Server-Sent Events.

        Yields chunk dictionaries:
          - {"type": "metadata", "predicate": ..., "query_result": ...}
          - {"type": "token", "token": "..."}
        """
        payload = {"question": question, "session_id": session_id}

        try:
            # We use stream with a timeout of None to support long streaming sessions
            with self._client.stream(
                "POST", f"{self.base_url}/chat/stream", json=payload, timeout=None
            ) as response:
                if response.status_code != 200:
                    # Read error response body
                    response.read()
                    raise APIResponseError(response.status_code, response.text)

                for line in response.iter_lines():
                    if not line:
                        continue

                    # SSE lines start with "data: "
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            yield data
                        except (json.JSONDecodeError, ValueError) as exc:
                            yield {
                                "type": "error",
                                "error": f"JSON decoding failed: {exc}",
                            }

        except httpx.RequestError as exc:
            raise APIConnectionError("Unable to stream response from server.") from exc
