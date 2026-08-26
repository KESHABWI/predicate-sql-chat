"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    app_name: str = "predicate-sql-chat"
    app_env: str = "development"
    log_level: str = "INFO"  # Options: CRITICAL, ERROR, WARNING, INFO, DEBUG
    api_key: str = ""  # Optional API authentication key for securing endpoints

    # Database
    database_url: str = "sqlite+aiosqlite:///./banking.db"

    # Groq
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Ollama
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_embedding_model: str = "nomic-embed-text"

    # CORS
    cors_origins: list[str] = Field(default=["*"])

    # ChromaDB
    chroma_persist_directory: str = "./chroma_db"
    chroma_collection_name: str = "banking_schema"

    # Vector routing threshold
    vector_similarity_threshold: float = Field(default=0.5, ge=0.0, le=1.0)

    # LLM provider fallback order.
    # Comma-separated list of provider names. The FallbackChain will try them
    # left-to-right, skipping any provider whose credentials are missing.
    # Valid names: groq, gemini, ollama
    # Example .env: LLM_FALLBACK_ORDER=groq,gemini,ollama
    llm_fallback_order: list[str] = Field(
        default=["groq", "gemini", "ollama"],
    )

    # Seconds to wait for an LLM provider response before treating it as
    # unavailable and moving to the next provider in the chain.
    llm_provider_timeout: float = Field(default=30.0, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
