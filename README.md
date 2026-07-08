# PredicateLogicSQL — Banking Chatbot

A natural language interface for banking databases that translates English queries into validated predicate logic objects, ensuring safe database execution without ever generating raw SQL.

---

> [!IMPORTANT]
> **The Security Guarantee**: The LLM *never* generates or executes raw SQL. Instead, all natural language inputs are parsed into a validated Pydantic `PredicateExpression` structure. The application layer translates these structures into parameterized queries. This architecture completely eliminates the risk of SQL injection.

---

## Architecture

The following diagram illustrates the flow from a user question down to database retrieval and response generation:

```mermaid
graph TD
    User([User])
    UI[Streamlit UI / Terminal CLI]
    API[FastAPI Endpoint: POST /api/v1/chat]
    NLP[NLP Parser: LangChain Structured Output]
    Exec[Query Executor: Repository Dispatch]
    DB[(SQLite EAV Database)]
    Resp[Response Generator: Natural Language Answer]
    
    User -->|Asks Question| UI
    User -->|HTTP requests| API
    UI -->|API / SSE stream| API
    API -->|lifespan/workflow| NLP
    
    subgraph Fallback [LLM Fallback Chain]
        Groq[Groq: llama-3.3-70b-versatile]
        Gemini[Gemini: gemini-2.0-flash]
        Ollama[Ollama: Local llama3.2]
        Groq -.->|if fails| Gemini
        Gemini -.->|if fails| Ollama
    end
    
    NLP -->|Uses| Fallback
    Fallback -->|Outputs PredicateExpression| NLP
    NLP -->|Sends PredicateExpression| Exec
    Exec -->|Safe parameterized lookup| DB
    DB -->|Returns QueryResult rows| Exec
    Exec -->|Sends QueryResult| Resp
    Resp -->|Translates to NL| User
```

### EAV Database Schema
Everything is stored in three tables:
- **`entities`**: Stores instances of customers, accounts, loans, bank information, interest rates, and database schema metadata.
- **`attributes`**: Stores definitions of properties (e.g. `balance`, `interest_rate`, `swift_code`).
- **`entity_values`**: Stores actual values associating an entity with an attribute.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Language** | Python >= 3.14 | Runtime platform |
| **API Framework** | FastAPI + Uvicorn | REST APIs + SSE streaming |
| **Web UI** | Streamlit | Desktop-class demo application |
| **Database** | SQLite + aiosqlite | Asynchronous local database |
| **ORM** | SQLAlchemy 2.x (async) | Database schema and queries |
| **Workflow Engine**| LangGraph | Orchestrator for conversation graphs |
| **LLM Integration**| LangChain | LLM structured output and fallback chains |
| **Validation** | Pydantic v2 | Schema validation & configuration |
| **Logging** | Structlog | Structured developer logs |
| **DX / Packaging** | uv | Lightning-fast dependency management |

---

## Project Structure

```
predicate-sql-chat/
├── app/
│   ├── main.py                     ← FastAPI app entrypoint + lifespan configuration
│   ├── api/
│   │   └── v1/routes/
│   │       ├── chat.py             ← API routes for chat execution (standard + streaming)
│   │       ├── chats.py            ← API routes for chat session and message CRUD operations
│   │       └── schema.py           ← API routes for EAV schema introspection
│   ├── core/
│   │   ├── config.py               ← App settings loaded from .env via Pydantic
│   │   ├── exceptions.py           ← Custom error hierarchy (PredicateSQLChatError, etc.)
│   │   └── logging.py              ← Structured JSON log configurations
│   ├── db/
│   │   ├── base.py                 ← Async engine and session factory
│   │   ├── seed.py                 ← Seed EAV database with mock data
│   │   └── models/
│   │       ├── eav.py              ← Entity, Attribute, and EntityValue ORM models
│   │       └── chat_history.py     ← ChatSession and ChatMessage ORM persistence models
│   ├── domain/
│   │   ├── predicates.py           ← Pure domain models: PredicateExpression, FilterCondition
│   │   └── specifications.py       ← Specification rules for table/column validations
│   ├── infrastructure/
│   │   ├── llm/
│   │   │   ├── base.py             ← LLMProvider Protocol interface definition
│   │   │   ├── fallback_chain.py   ← Chain of Responsibility fallback chain implementation
│   │   │   ├── groq_provider.py    ← Groq LLM integration
│   │   │   ├── gemini_provider.py  ← Gemini LLM integration
│   │   │   └── ollama_provider.py  ← Local Ollama LLM integration
│   │   └── repositories/
│   │       ├── base.py             ← Base repository helpers
│   │       ├── chat_history_repository.py ← Handles conversation session & message storage
│   │       ├── eav_repository.py   ← EAV reading and schema operations
│   │       ├── operator_dispatch.py← Dispatch map for execution filters (SQL + post-fetch)
│   │       └── [entity]_repository.py ← Repositories for customers, accounts, loans, etc.
│   ├── schemas/
│   │   └── chat.py                 ← API request/response schemas (ChatRequest, ChatResponse)
│   └── application/
│       ├── query_executor.py       ← Validates and runs PredicateExpressions against DB
│       ├── use_cases.py            ← ChatUseCase coordinating workflow & persistence
│       └── workflow/
│           ├── graph.py            ← LangGraph conversational state machine
│           ├── nodes.py            ← Workflow nodes (parse, query, reply)
│           └── state.py            ← Conversational state dictionary schema
├── streamlit_app/                  
│   ├── styles/
│   │   └── theme.css               ← Dark glassmorphism stylesheet for Streamlit UI
│   └── api_client.py               ← API connection client for Streamlit UI
├── tests/
│   ├── unit/                       ← Unit tests for domain, use cases, and repositories
│   └── integration/                ← Integration tests for complete API pipelines
├── chat.py                         ← CLI terminal chat loop wrapper
├── streamlit_ui.py                 ← Main page runner for the Streamlit UI
├── pyproject.toml                  ← Project configurations and lock versions
├── Makefile                        ← Development automation command configurations
└── .gitignore                      ← Tailored files and directories to ignore
```

---

## Quickstart

Follow these instructions to clone the repository and run both the FastAPI server and the Streamlit UI locally:

### 1. Prerequisites
- **Python 3.14+**
- **uv** package manager installed (install via `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Ollama** running locally if using the local fallback model:
  ```bash
  ollama pull nomic-embed-text
  ollama pull llama3.2
  ```

### 2. Installation
Clone the repository and install all dependencies:
```bash
git clone https://github.com/your-username/predicate-sql-chat.git
cd predicate-sql-chat
make install
```

### 3. Configure Environment
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Open `.env` and fill in your keys (e.g. `GROQ_API_KEY`, `GEMINI_API_KEY`):
```env
APP_ENV=development
LOG_LEVEL=INFO
DATABASE_URL=sqlite+aiosqlite:///./banking.db

GROQ_API_KEY=your-groq-key-here
GROQ_MODEL=llama-3.3-70b-versatile

GEMINI_API_KEY=your-gemini-key-here
GEMINI_MODEL=gemini-2.0-flash

OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_EMBEDDING_MODEL=nomic-embed-text

CHROMA_PERSIST_DIRECTORY=./chroma_db
CHROMA_COLLECTION_NAME=banking_schema
```

### 4. Create and Seed Database
Reset the local database and populate EAV tables with sample records:
```bash
make db-reset
```

### 5. Launch Application
Start the FastAPI backend and Streamlit UI together:
```bash
make dev
```
Once initialized:
- **FastAPI API** will run at `http://localhost:8000` (docs available at `/docs`)
- **Streamlit Demo UI** will open at `http://localhost:8501`

---

## Usage Examples

Below are typical questions the chatbot can answer, showing how they parse into validated predicates and execute:

### Example 1: Accounts list & balances
- **Question**: "What is my account balance?"
- **Predicate**:
  ```python
  PredicateExpression(
      table="accounts",
      conditions=[],
      select_fields=["account_number", "account_type", "current_balance"],
      limit=20
  )
  ```
- **Answer**: "You have one account with a balance above $50,000. Account Number: ACC-0003001, Account Type: checking, Current Balance: $450,000.00."

### Example 2: Out of scope filtering
- **Question**: "Do I have any active loans?"
- **Predicate**:
  ```python
  PredicateExpression(
      table="loans",
      conditions=[
          FilterCondition(field="loan_status", operator="eq", value="active")
      ],
      select_fields=["loan_reference", "loan_type", "outstanding_balance", "loan_status"],
      limit=10
  )
  ```
- **Answer**: "You have one active loan: Mortgage (Ref: LN-0005001) with an outstanding balance of $237,500.00."

---

## Development Workflow

Every developer workflow target has a short and memorable name in the `Makefile`.

### Quality & Verifications
Run the complete CI quality check:
```bash
make check
```
This is a composite target that performs:
1. **Linting** (`make lint` via Ruff)
2. **Type Checking** (`make typecheck` via Mypy)
3. **Tests** (`make test` via Pytest)

You can run these separately:
```bash
make lint       # Run linter checks
make format     # Auto-format files
make typecheck  # Run strict static typing check
make test       # Run all tests
```

### Adding a New LLM Provider
To add a new LLM provider (e.g. Anthropic):
1. **Create Provider Class**: Add a new file `app/infrastructure/llm/anthropic_provider.py`. Implement the `LLMProvider` Protocol. Ensure all provider exceptions are caught and wrapped in `ProviderUnavailableError`.
2. **Register Provider**: Register your new provider in the FallbackChain factory class at `app/infrastructure/llm/fallback_chain.py`.
3. **Environment Keys**: Add any new environment variables to `Settings` inside `app/core/config.py`.

### Adding a New Operator
To add support for a new query operator (e.g. `LIKE` or `BETWEEN`):
1. **Extend Domain**: Add the operator representation to `ComparisonOperator` enum inside `app/domain/predicates.py`.
2. **Register Dispatch Execution**: Register the operator's execution resolver (both SQL and Python post-fetch filters) inside `app/infrastructure/repositories/operator_dispatch.py`.

---

## Environment Variables Reference

| Variable | Purpose | Required? | Default |
|---|---|---|---|
| `APP_ENV` | Application environment profile (`development`, `production`) | Optional | `development` |
| `LOG_LEVEL` | Application logging verbosity (`DEBUG`, `INFO`, `ERROR`) | Optional | `INFO` |
| `DATABASE_URL` | SQLAlchemy SQLite database connection string | Optional | `sqlite+aiosqlite:///./banking.db` |
| `GROQ_API_KEY` | API key to authentic Groq Cloud requests | Required | - |
| `GROQ_MODEL` | Groq LLM model name identifier | Optional | `llama-3.3-70b-versatile` |
| `GEMINI_API_KEY` | API key to authentic Google AI Studio requests | Required | - |
| `GEMINI_MODEL` | Google Gemini model name identifier | Optional | `gemini-2.0-flash` |
| `OLLAMA_URL` | Endpoint host URL for local Ollama server | Optional | `http://localhost:11434` |
| `OLLAMA_MODEL` | Local Ollama LLM model name identifier | Optional | `llama3.2` |
| `OLLAMA_EMBEDDING_MODEL` | Local Ollama embedding model identifier | Optional | `nomic-embed-text` |
| `CHROMA_PERSIST_DIRECTORY` | Location to persist schema embedding data | Optional | `./chroma_db` |
| `CHROMA_COLLECTION_NAME` | Schema RAG vector collection key | Optional | `banking_schema` |
| `LLM_FALLBACK_ORDER` | Sequence of LLM providers to try in order | Optional | `groq,gemini,ollama` |
| `LLM_PROVIDER_TIMEOUT` | Time limit in seconds before a provider fails | Optional | `30.0` |

---

## Limitations / Known Tradeoffs

1. **Python Post-Fetch Filtering**: For tables like `customers`, `accounts`, and `loans`, data is fetched and reconstructed from EAV format into flat structures, and filtering is applied in Python memory (post-fetch). This is simple and extensible for dynamic schema columns but scales poorly with millions of rows compared to native indexes.
2. **Demo-Grade Streamlit UI**: Streamlit is utilized to showcase interactive chat sessions and schema introspection. It is designed for demos and rapid validation. A custom Next.js frontend is recommended for consumer-grade production applications.
3. **SQLite Single-Node Datastore**: SQLite handles storage in a local file. It is extremely fast for local testing and read-heavy workloads but does not support horizontally distributed deployments or concurrent write lock scaling.

---

## License

This project is licensed under the terms of the MIT license.
