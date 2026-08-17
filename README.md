# PredicateLogicSQL — Banking Chatbot

[![Python 3.14+](https://img.shields.io/badge/python-3.14+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![LangChain](https://img.shields.io/badge/LangChain-121212?style=for-the-badge&logo=chainlink&logoColor=white)](https://www.langchain.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-FF6F61?style=for-the-badge&logo=diagrams.net&logoColor=white)](https://www.langchain.com/langgraph)
[![License MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

A natural language interface for banking databases that translates user queries into validated predicate logic objects, ensuring safe database execution without ever generating or executing raw SQL strings.

---

> [!IMPORTANT]
> **The Zero Raw SQL Security Guarantee**: The LLM *never* generates or executes raw SQL code. Instead, natural language inputs are parsed into a strictly validated Pydantic `PredicateExpression` structure. The application layer translates these validated structures into parameterized database queries. This architecture completely eliminates the risk of SQL injection attacks.

---

## Architecture

The diagram below outlines the end-to-end request lifecycle, from natural language input to safe execution against the Entity-Attribute-Value (EAV) database and response generation:

```mermaid
graph TD
    User([User / Client])
    UI[Streamlit Demo UI / Terminal CLI]
    API[FastAPI Router: /api/v1/chat]
    NLP[NLP Parser: LangChain Structured Output]
    Exec[Query Executor: Repository Dispatch]
    DB[(SQLite EAV Datastore)]
    Resp[Response Generator: Natural Language Answer]
    
    User -->|Asks Question| UI
    User -->|HTTP API / SSE| API
    UI -->|API Calls / SSE Stream| API
    API -->|LangGraph Workflow| NLP
    
    subgraph Fallback [LLM Provider Fallback Chain]
        Groq[Groq: llama-3.3-70b-versatile]
        Gemini[Gemini: gemini-2.0-flash]
        Ollama[Ollama: Local llama3.2]
        Groq -.->|if unavailable| Gemini
        Gemini -.->|if unavailable| Ollama
    end
    
    NLP -->|Queries| Fallback
    Fallback -->|Returns PredicateExpression| NLP
    NLP -->|Passes PredicateExpression| Exec
    Exec -->|Safe Parameterized Filter| DB
    DB -->|Returns QueryResult Rows| Exec
    Exec -->|Passes QueryResult| Resp
    Resp -->|Natural Language Answer| User
```

### Entity-Attribute-Value (EAV) Database Schema
All domain data (customers, accounts, loans, bank info, interest rates, schema metadata) is stored flexibly using an EAV pattern across three primary tables:
- **`entities`**: Unique entity instances (`customer_id`, `account_id`, `loan_id`, etc.).
- **`attributes`**: Attribute definitions (`balance`, `interest_rate`, `swift_code`, `kyc_status`).
- **`entity_values`**: Typed value mappings associating an entity with an attribute value.

---

## Key Features

- 🛡️ **SQL Injection Protection**: Translates natural language strictly into validated Pydantic predicate structures instead of raw SQL code.
- 🕸️ **Knowledge Graph Traversal Engine**: Multi-hop entity graph path traversals (`Customer -> Account -> Loan`) over the EAV dataset with Schema Graph RAG.
- 📊 **Aggregations & Financial Analytics**: Calculate `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` over entity attributes and groups safely.
- 🔄 **Reflexive LangGraph Self-Correction**: Stateful retry feedback loop automatically correcting invalid LLM predicates before final execution.
- ⚡ **Multi-Provider LLM Fallback**: Automatic Chain-of-Responsibility fallback across Groq, Google Gemini, and local Ollama instances.
- ⚡ **Real-Time SSE Streaming**: Async FastAPI streaming endpoint (`/api/v1/chat/stream`) sending live token updates and predicate metadata to clients.
- 🎨 **Modern Streamlit Demo UI**: Dark glassmorphism interface with Knowledge Graph Explorer, chat session switching, live execution timing, and predicate inspector.
- 🧪 **Automated Evaluation Benchmark Suite**: Test suite evaluating multi-hop traversals, aggregates, and self-correction accuracy.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Language** | Python >= 3.14 | Core execution runtime |
| **API Framework** | FastAPI + Uvicorn | High-performance REST APIs + SSE streaming |
| **Web Interface** | Streamlit | Dark-themed interactive web UI |
| **Database** | SQLite + aiosqlite | Asynchronous local relational datastore |
| **ORM** | SQLAlchemy 2.x (async) | Async database session and schema modeling |
| **Workflow Engine**| LangGraph | Stateful conversational graph orchestration |
| **LLM Framework** | LangChain | Structured output parsing & provider integrations |
| **Validation** | Pydantic v2 | Strict schema validation and settings |
| **Logging** | Structlog | Structured JSON developer logging |
| **Package Manager**| uv | Lightning-fast Python dependency management |

---

## Project Structure

```
predicate-sql-chat/
├── app/
│   ├── main.py                     ← FastAPI app entrypoint & lifespan management
│   ├── api/
│   │   └── v1/routes/
│   │       ├── chat.py             ← API routes for chat execution (standard + SSE streaming)
│   │       ├── chats.py            ← API routes for chat sessions and message history
│   │       └── schema.py           ← API route for dynamic EAV schema introspection
│   ├── core/
│   │   ├── config.py               ← App settings loaded from .env via Pydantic
│   │   ├── exceptions.py           ← Centralized custom error hierarchy
│   │   └── logging.py              ← Structlog logging setup
│   ├── db/
│   │   ├── base.py                 ← Async SQLAlchemy engine and session factory
│   │   ├── seed.py                 ← EAV database seeder with sample banking data
│   │   └── models/
│   │       ├── eav.py              ← Entity, Attribute, and EntityValue ORM models
│   │       └── chat_history.py     ← ChatSession and ChatMessage persistence models
│   ├── domain/
│   │   ├── predicates.py           ← Pure domain models: PredicateExpression, FilterCondition
│   │   └── specifications.py       ← Specification rules for table and field validation
│   ├── infrastructure/
│   │   ├── llm/
│   │   │   ├── base.py             ← LLMProvider Protocol interface definition
│   │   │   ├── fallback_chain.py   ← Chain of Responsibility fallback implementation
│   │   │   ├── groq_provider.py    ← Groq LLM integration
│   │   │   ├── gemini_provider.py  ← Gemini LLM integration
│   │   │   └── ollama_provider.py  ← Local Ollama LLM integration
│   │   └── repositories/
│   │       ├── base.py             ← Base repository helper methods
│   │       ├── chat_history_repository.py ← Conversation history persistence
│   │       ├── eav_repository.py   ← EAV dataset query execution & schema fetching
│   │       └── operator_dispatch.py← Dispatch map for execution comparison operators
│   ├── schemas/
│   │   └── chat.py                 ← API request/response Pydantic models
│   └── application/
│       ├── query_executor.py       ← Validates and executes PredicateExpressions
│       ├── use_cases.py            ← ChatUseCase coordinating execution & persistence
│       └── workflow/
│           ├── graph.py            ← LangGraph state machine configuration
│           ├── nodes.py            ← Workflow node handlers (parse, query, reply)
│           └── state.py            ← Conversational state dictionary schema
├── streamlit_app/                  
│   ├── styles/
│   │   └── theme.css               ← Dark glassmorphism stylesheet for Streamlit UI
│   └── api_client.py               ← API connection client for Streamlit UI
├── tests/
│   ├── unit/                       ← Unit tests for domain, use cases, and repositories
│   └── integration/                ← Integration tests for full API pipelines
├── chat.py                         ← CLI terminal chat loop wrapper
├── streamlit_ui.py                 ← Streamlit web interface entry point
├── pyproject.toml                  ← Project dependencies and configuration
├── Makefile                        ← Automation targets (install, dev, seed, test)
└── .env.example                    ← Template environment configuration file
```

---

## Quickstart Guide

Follow these steps to clone the repository and run the application locally:

### 1. Prerequisites
- **Python 3.14+**
- **uv** package manager (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- *(Optional)* **Ollama** running locally if using local offline LLM fallback:
  ```bash
  ollama pull llama3.2
  ```

### 2. Clone & Install
Clone the repository and install dependencies using `uv`:
```bash
git clone https://github.com/KESHABWI/predicate-sql-chat.git
cd predicate-sql-chat
make install
```

### 3. Environment Configuration
Copy the example environment file to `.env`:
```bash
cp .env.example .env
```
Open `.env` and fill in your API keys:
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

LLM_FALLBACK_ORDER=groq,gemini,ollama
LLM_PROVIDER_TIMEOUT=30.0
```

### 4. Database Setup & Seeding
Initialize and seed the SQLite database with mock banking records (customers, accounts, loans, interest rates, branches):
```bash
make db-reset
```

### 5. Run the Application
Launch both the FastAPI backend and the Streamlit UI simultaneously:
```bash
make dev
```

Once running:
- **FastAPI API Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Streamlit Demo UI**: [http://localhost:8501](http://localhost:8501)

Alternatively, run individual components:
- `make run` — Launch FastAPI backend server (`http://localhost:8000`)
- `make ui` — Launch Streamlit UI (`http://localhost:8501`)
- `make chat` — Launch interactive CLI terminal chat

---

## API Reference

| Endpoint | Method | Description |
|---|---|---|
| `/api/v1/chat` | `POST` | Process a natural language question and return a structured response with parsed predicates. |
| `/api/v1/chat/stream` | `POST` | Process a question and stream Server-Sent Events (SSE) token by token. |
| `/api/v1/chats` | `GET` | List all active conversation sessions. |
| `/api/v1/chats/{session_id}/messages` | `GET` | Retrieve the chat message history for a given session. |
| `/api/v1/schema` | `GET` | Retrieve database tables, column metadata, and PII sensitivity indicators. |

---

## Query Examples & Predicate Structure

### Example 1: Account Balance Query
- **Natural Language Question**: *"Show all savings accounts"*
- **Parsed Predicate Expression**:
  ```python
  PredicateExpression(
      table="accounts",
      conditions=[
          FilterCondition(field="account_type", operator="eq", value="savings")
      ],
      select_fields=["account_number", "current_balance", "account_status"],
      limit=10
  )
  ```
- **Generated Answer**: *"You have 10 savings accounts. Account ACC-0001001 has a balance of NPR 580,000.00..."*

### Example 2: Loan Filtering Query
- **Natural Language Question**: *"Do I have any active mortgage loans?"*
- **Parsed Predicate Expression**:
  ```python
  PredicateExpression(
      table="loans",
      conditions=[
          FilterCondition(field="loan_type", operator="eq", value="mortgage"),
          FilterCondition(field="loan_status", operator="eq", value="active")
      ],
      select_fields=["loan_reference", "outstanding_balance", "loan_status"],
      limit=10
  )
  ```

---

## Developer Automation (`Makefile`)

Every common developer task is accessible via short `make` targets:

```bash
make install          # Install dependencies via uv sync
make dev              # Run FastAPI backend + Streamlit UI concurrently
make run              # Start FastAPI backend server with hot reload
make ui               # Start Streamlit web UI
make chat             # Start terminal CLI chat interface
make seed             # Populate database with mock data
make db-reset         # Recreate database tables and re-seed
make test             # Run pytest test suite (24 tests)
make test-unit        # Run unit tests only
make test-integration # Run integration tests only
make clean            # Remove pycache, temp files, and caches
make help             # Display Makefile command summary
```

---

## License

Distributed under the MIT License. See `LICENSE` for more information.
