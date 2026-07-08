# ==============================================================================
# PredicateLogicSQL Banking Chatbot Makefile
# ==============================================================================
# Prerequisites: Python 3.14+ and 'uv' package manager installed.
# To see all commands, run: make help (or just make)
# ==============================================================================

.DEFAULT_GOAL := help

# Read .env file to configure host and port if defined, otherwise use defaults
ifneq (,$(wildcard .env))
    include .env
    export
endif

HOST ?= 127.0.0.1
PORT ?= 8000
UI_PORT ?= 8501
DB_FILE ?= banking.db

.PHONY: install run chat ui dev seed db-reset test test-unit test-integration lint format typecheck check clean help

help: ## Display this help message
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Dependencies ──────────────────────────────────────────────────────────────

install: ## Install all dependencies including dev/test extras
	uv sync

# ── Running Applications ──────────────────────────────────────────────────────

run: ## Start the FastAPI backend with Uvicorn (reload enabled)
	uv run uvicorn app.main:app --host $(HOST) --port $(PORT) --reload

chat: ## Run the terminal chat loop directly against the pipeline
	uv run python chat.py

ui: ## Run the Streamlit demo UI (assumes backend is running on HOST:PORT)
	uv run streamlit run streamlit_ui.py --server.port $(UI_PORT) --server.address $(HOST)

dev: ## Run both backend (background) and Streamlit UI (foreground)
	@echo "Starting FastAPI backend on $(HOST):$(PORT) in background..."
	@uv run uvicorn app.main:app --host $(HOST) --port $(PORT) --reload & PID=$$!; \
	trap "kill $$PID 2>/dev/null || true" EXIT INT TERM; \
	echo "Waiting 3 seconds for backend to initialize..."; \
	sleep 3; \
	echo "Starting Streamlit UI on $(HOST):$(UI_PORT)..."; \
	uv run streamlit run streamlit_ui.py --server.port $(UI_PORT) --server.address $(HOST); \
	kill $$PID 2>/dev/null || true

# ── Database Operations ───────────────────────────────────────────────────────

seed: ## Seed the EAV SQLite database with banking data (safe to run repeatedly)
	uv run python -m app.db.seed

db-reset: ## [DESTRUCTIVE] Delete the database, recreate schema and re-seed
	@echo "Resetting database..."
	rm -f $(DB_FILE)
	uv run python -m app.db.seed --reset
	@echo "Database successfully reset and seeded."


# ── Verification & Quality ────────────────────────────────────────────────────

test: ## Run the full test suite, fail on first error, show short traceback
	uv run pytest tests/ -x --tb=short

test-unit: ## Run unit tests only, fail on first error, show short traceback
	uv run pytest tests/unit/ -x --tb=short

test-integration: ## Run integration tests only, fail on first error, show short traceback
	uv run pytest tests/integration/ -x --tb=short

lint: ## Run Ruff check to lint the codebase
	uv run ruff check .

format: ## Run Ruff format to automatically format the codebase
	uv run ruff format .

typecheck: ## Run Mypy to typecheck the codebase
	uv run mypy app

check: lint typecheck test ## Run composite check: lint + typecheck + test

# ── Cleanup ───────────────────────────────────────────────────────────────────

clean: ## Remove __pycache__, cache directories, and build artifacts
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist *.egg-info
