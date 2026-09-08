# Architecture Overview

The College AI Assistant is built using **FastAPI**, **SQLAlchemy 2.0**, and **PostgreSQL with PGVector**. The application is structured using a clean, layered architecture separating HTTP routing, validation, business services, and database persistence.

---

## 1. System Architecture Diagram

```text
               ┌────────────────────────────────────────────────────────┐
               │                  Clients & Frontend                    │
               │        (Browser Chat UI, REST Consumers, Mobile)        │
               └───────────────────────┬────────────────────────────────┘
                                       │ HTTP / WebSocket
                                       ▼
               ┌────────────────────────────────────────────────────────┐
               │                     FastAPI App                        │
               │                   (app/main.py)                        │
               └───────────────────────┬────────────────────────────────┘
                                       │
         ┌─────────────────────────────┴─────────────────────────────┐
         ▼                                                           ▼
┌─────────────────────────────────┐                 ┌─────────────────────────────────┐
│       API Layer (/api/v1)       │                 │         WebSocket Layer         │
│   auth, courses, departments,   │                 │      app/websocket/chat.py      │
│     documents, chat, portal     │                 │        Realtime streaming       │
└────────────────┬────────────────┘                 └────────────────┬────────────────┘
                 │                                                   │
                 └─────────────────────────┬─────────────────────────┘
                                           │
                                           ▼
                 ┌───────────────────────────────────────────────────┐
                 │                  Services Layer                   │
                 │   rag_service, vector_store, chunking, embedding, │
                 │   document_loader, chat_service, prompt_builder   │
                 └─────────────────────────┬─────────────────────────┘
                                           │
         ┌─────────────────────────────────┴─────────────────────────────────┐
         ▼                                                                   ▼
┌───────────────────────────────────┐                       ┌───────────────────────────────────┐
│            LLM Layer              │                       │             DB Layer              │
│       GroqProvider (API)          │                       │         SQLAlchemy Models         │
│      RetrievalOnlyProvider        │                       │       PostgreSQL + PGVector       │
└───────────────────────────────────┘                       └───────────────────────────────────┘
```

---

## 2. Directory Layout & Key Responsibilities

```text
app/
├── api/
│   └── v1/
│       ├── api.py                    # Aggregates API routers
│       └── endpoints/
│           ├── auth.py               # Authentication (register, login, me)
│           ├── chat.py               # REST chat & session management
│           ├── courses.py            # Course CRUD
│           ├── departments.py        # Department CRUD
│           ├── documents.py          # Document upload & vector indexing
│           ├── enrollments.py        # Course enrollments
│           ├── service_requests.py   # Student service requests
│           ├── student_portal.py     # Student dashboard aggregator
│           └── students.py           # Student profile administration
├── core/
│   ├── config.py                     # Pydantic BaseSettings (.env loading)
│   ├── logging.py                    # Central logging formatters
│   └── security.py                   # Password hashing, JWT, RBAC dependencies
├── db/
│   ├── base.py                       # Declarative Base
│   ├── session.py                    # SessionLocal and get_db dependency
│   └── models/                       # SQLAlchemy ORM entities
├── llm/
│   ├── factory.py                    # get_provider() factory selector
│   ├── groq_provider.py              # Groq Cloud API implementation
│   └── retrieval_only.py             # Default key-free extractive provider
├── schemas/                          # Pydantic v2 schemas for request/response
├── services/
│   ├── chat_service.py               # High-level RAG orchestration
│   ├── chunking.py                   # Sliding window text chunking
│   ├── document_loader.py            # PDF, DOCX, TXT parsers & validation
│   ├── embedding.py                  # SentenceTransformer vectorization
│   ├── prompt_builder.py             # Grounded prompt engineering
│   ├── rag_service.py                # Document indexing and retrieval façade
│   └── vector_store.py               # PostgreSQL PGVector cosine search
├── static/                           # Web client (HTML, CSS, JavaScript)
└── websocket/
    └── chat_handler.py               # WebSocket event loop handler
```

---

## 3. Detailed Request Lifecycle: RAG Chat Example

Here is how a message travels across each architectural boundary when a user asks a question:

### 1. HTTP Ingestion (`app/api/v1/endpoints/chat.py`)
- The client sends `POST /api/v1/chat` with `{"message": "What are the requirements for BCA?"}` and a `Bearer <token>`.
- FastAPI validates the token via `get_current_user` ([security.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/core/security.py)).
- The endpoint calls `answer_question(db, payload.message, user_id, session_id)` in [chat_service.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/services/chat_service.py).

### 2. Retrieval & Semantic Search (`app/services/vector_store.py`)
- The question is converted to an embedding: `query_vector = embed(query)` via [embedding.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/services/embedding.py).
- PGVector calculates cosine distance in PostgreSQL:
  ```sql
  SELECT knowledge_chunks.*, knowledge_documents.*,
         knowledge_chunks.embedding <=> :query_vector AS distance
  FROM knowledge_chunks
  JOIN knowledge_documents ON knowledge_documents.id = knowledge_chunks.document_id
  WHERE knowledge_documents.status IN ('indexed', 'processed')
  ORDER BY distance ASC
  LIMIT 5;
  ```
- Similarity score is computed as `1 - distance`. Chunks meeting `RETRIEVAL_MIN_SCORE` (e.g., 0.35) are retained.

### 3. Prompt Grounding (`app/services/prompt_builder.py`)
- If chunks exist, `build_grounded_prompt(question, contexts)` surrounds the question with extracted document excerpts.
- Instructions explicitly instruct the model: *"Answer the question using the provided context from college documents. If the context does not contain enough information, say so."*

### 4. Generation (`app/llm/`)
- `get_provider()` selects:
  - `GroqProvider`: Sends context and prompt to Groq (`llama3-8b-8192`) via HTTP.
  - `RetrievalOnlyProvider`: Returns approved excerpts without external API calls.

### 5. Persistence & Response
- If authenticated, the session and message (with JSON-serialized source references) are saved in `chat_messages`.
- `ChatResponse` is serialized to JSON and returned to the client:
  ```json
  {
    "answer": "...",
    "sources": [{"document_id": 1, "filename": "handbook.pdf", "page_number": 3, "chunk_id": 12}]
  }
  ```

---

## 4. Database Schema Overview

The system uses PostgreSQL with the following core entities:

- **Users & Identity**: Manages authentication (`User` model) and role-based access control (Admin, Student, Staff).
- **Academic Core**: 
  - `Department`: Groups related academic courses and staff.
  - `Course`: Specific class offerings.
  - `Enrollment`: Many-to-many mapping between `User` (Student) and `Course`.
- **RAG Knowledge Base**:
  - `KnowledgeDocument`: Tracks uploaded files (PDF, DOCX, TXT) and processing status.
  - `KnowledgeChunk`: Sliced segments of document text. Contains the `pgvector` embedding field for semantic search.
- **Chat Context**:
  - `ChatSession`: Tracks an individual conversation thread.
  - `ChatMessage`: Individual prompts and AI responses, storing referenced source chunks for transparency.

---

## 5. Security & Authentication Flow

1. **Authentication**: Uses OAuth2 with Password Flow (Bearer JWT).
   - The `/api/v1/auth/login` endpoint verifies credentials and issues a short-lived access token.
2. **Authorization**:
   - Endpoints are protected by the `get_current_user` FastAPI dependency.
   - Role-based access control is enforced via route dependencies (e.g., restricting department creation to admins).
3. **Data Security**:
   - Passwords are salted and hashed using `bcrypt` (via `passlib`).
   - CORS is strictly configured to only allow the verified frontend domains.

---

## 6. Testing & Deployment Strategy

- **Automated Testing**: 
  - Uses `pytest` with FastAPI's `TestClient`.
  - External LLM API calls are mocked during tests to ensure fast, deterministic execution without network overhead.
- **Deployment**:
  - The application runs directly with Uvicorn alongside a PostgreSQL database with the PGVector extension.
- **CI/CD**:
  - Basic workflows are defined to run linting (`flake8`, `black`) and the test suite on each pull request.
