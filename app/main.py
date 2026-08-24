"""FastAPI application entry point with lifespan startup sequence."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes.chat import router as chat_router
from app.api.v1.routes.chats import router as chats_router
from app.api.v1.routes.schema import router as schema_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.db.base import Base, async_engine, async_session_factory
from app.db.models.chat_history import ChatMessage, ChatSession  # noqa: F401

# Register ORM models so Base.metadata includes all tables before create_all
from app.db.models.eav import Attribute, Entity, EntityValue  # noqa: F401
from app.db.seed import seed_database

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def application_lifespan(app: FastAPI):
    """Startup and shutdown sequence."""
    setup_logging()
    logger.info("application_starting", environment=settings.app_env)

    # Create DB tables
    async with async_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    logger.info("database_tables_ready")

    # Seed EAV data
    async with async_session_factory() as session:
        await seed_database(session)
    logger.info("eav_seed_complete")

    logger.info("application_ready", host="0.0.0.0", port=8000)

    yield

    await async_engine.dispose()
    logger.info("application_shutdown")


app = FastAPI(
    title="PredicateLogicSQL",
    description="NL → Predicate Logic → SQL for banking",
    version="0.1.0",
    lifespan=application_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router, prefix="/api/v1")
app.include_router(chats_router, prefix="/api/v1")
app.include_router(schema_router, prefix="/api/v1")


@app.get("/health")
async def health_check() -> dict:
    """Liveness probe."""
    return {"status": "ok", "env": settings.app_env}
