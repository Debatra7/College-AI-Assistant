# Architecture and request flow

This page explains how the current application is arranged and how a request moves through it. The main entry point is `app/main.py`; the REST route collection is assembled in `app/api/v1/router.py`.

## At a glance

```text
Browser / API client
       |
       | HTTP REST, or WebSocket for chat
       v
FastAPI application (app/main.py)
       |
       +--> REST routes (/api/v1/...)
       |       |
       |       +--> Pydantic schemas validate input and shape output
       |       +--> Endpoint functions enforce route-specific permissions
       |       +--> Services perform chat, file parsing, and retrieval work
       |       +--> SQLAlchemy models read and write PostgreSQL
       |
       +--> WebSocket chat (/ws/chat)
               |
               +--> shared chat service
                       |
                       +--> embedding model and vector/keyword search
                       +--> retrieval-only provider or optional Groq provider
                       +--> saved chat session and message records
```

The browser interface is a single static HTML/CSS/JavaScript application under `app/static`. It calls the REST API and uses the WebSocket endpoint for realtime chat events. REST calls use JSON except for login form data and multipart document uploads.

## Main folders

| Folder or file | Responsibility |
|---|---|
| `app/main.py` | Creates the FastAPI app, mounts static files, registers API routes, serves the HTML page, seeds the admin account at startup, and authenticates WebSocket connections. |
| `app/api/v1/router.py` | Includes each versioned endpoint router and applies admin/staff protection to academic administration routes. |
| `app/api/v1/endpoints/` | Implements HTTP behavior for authentication, records, documents, chat, the dashboard, and health checks. |
| `app/schemas/` | Pydantic models for input validation and response serialization. These are separate from database models. |
| `app/core/config.py` | Loads settings from environment variables and `.env`. Settings are cached. |
| `app/core/security.py` | Password hashing, JWT creation and decoding, and reusable current-user/role dependencies. |
| `app/db/` | SQLAlchemy base, engine/session setup, admin seeding, and database entities. |
| `app/services/` | Document extraction, chunking, embedding, retrieval, prompt creation, and chat orchestration. |
| `app/llm/` | Provider selection, retrieval-only responses, and the optional Groq HTTP client. |
| `app/websocket/chat_handler.py` | Receives chat messages and sends ready, processing, answer, and error events. |
| `app/static/` | Browser user interface, styles, icons, and client-side API code. |
| `alembic/` | Database migration configuration and revision files. |
| `tests/` | Unit tests and PostgreSQL integration tests. |

## Application startup and pages

When `app.main` is imported, it creates the FastAPI application and mounts the `/static` directory. On application startup, it calls `ensure_admin` to create the account for the configured `ADMIN_EMAIL` and `ADMIN_PASSWORD` if that email is not already present.

The following paths return the same `app/static/index.html` page: `/`, `/chat`, `/admin.html`, `/staff.html`, and `/student.html`. They are not separate HTML applications. The JavaScript loads the current user from `/api/v1/auth/me` and selects the role-appropriate view.

The app also has public health routes:

- Versioned: `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready`
- Unversioned: `/health`, `/health/live`, `/health/ready`

All of these currently return `{"status": "ok"}`. The live and ready handlers do not currently check the database or other dependencies.

## REST request lifecycle

For a typical protected REST request:

1. FastAPI matches the URL and method to an endpoint in `app/api/v1/endpoints/`.
2. Pydantic validates the JSON body or form fields against the endpoint's schema.
3. Dependencies load the database session and, where required, read a bearer token and resolve the current user.
4. Route dependencies check a role or the endpoint checks data ownership.
5. The endpoint calls database operations or a service and returns a value.
6. FastAPI serializes the result through its response schema.

The database session dependency closes its SQLAlchemy session after each request. The engine is configured with `pool_pre_ping=True` so SQLAlchemy checks a pooled connection before using it.

## Chat request lifecycle

Both `POST /api/v1/chat` and `POST /api/v1/chat/ask` call the same `answer_question` service. The WebSocket handler also calls that service, so retrieval and answer behavior is shared:

1. Strip whitespace from the question. An empty question is rejected.
2. Convert the question to a normalized embedding.
3. Retrieve candidate chunks from documents with status `indexed` or `processed`.
4. Combine vector similarity with keyword overlap, then remove duplicate text passages.
5. Keep up to the configured number of results that meet `RETRIEVAL_MIN_SCORE`.
6. If no results remain, return the fixed no-answer message and an empty source list.
7. Otherwise, send the matching text to the configured answer provider.
8. For a database-backed user, create a chat session if needed, save the question, answer, and serialized source references, and return the session and message IDs.

The default provider does not generate new prose: it returns the retrieved excerpts. The optional Groq provider sends the question and context to Groq with a prompt that asks it to stay within the supplied college text.

## Document processing lifecycle

When an admin or staff member uploads a file:

1. The endpoint reads it in 64 KiB pieces and rejects it if it exceeds `MAX_UPLOAD_SIZE_MB`.
2. It validates the extension and reported content type.
3. It stores the file in `UPLOAD_DIR` with a generated name.
4. It creates a `KnowledgeDocument` row with status `processing`.
5. It extracts text, splits it into chunks, embeds each chunk, and stores chunks in PostgreSQL.
6. If chunks were saved successfully, the status becomes `indexed`. A file with no extractable text fails.
7. If processing fails, the document is marked `failed` with an error message. Staff can retry it with the reindex endpoints.

There is no OCR step. PDF extraction uses text available in each PDF page; image-only pages can yield no text.

## Database and external services

PostgreSQL is the application's expected database. PGVector stores 384-number embeddings and performs cosine-distance candidate search. The integration tests also require PostgreSQL with the `vector` extension.

The sentence-transformer model is loaded lazily and cached in the process. It may download model files the first time it is used. Groq is optional; when `LLM_PROVIDER=groq` and a key is configured, chat answers require an outbound HTTPS request to Groq.

## Where to find more detail

- [API endpoints and payload shapes](api_reference.md)
- [Authentication and permission rules](authentication.md)
- [Tables, relationships, and migrations](database.md)
- [Upload, retrieval, and answer generation](rag_system.md)

## Component responsibilities in more detail

### API router and endpoint modules

`app/api/v1/router.py` mounts the versioned route groups. It applies the `admin`/`staff` dependency at the router level for departments, courses, students, and enrollments. Other groups have their own rules: for example, `/users` requires `admin`, while chat requires a valid user and service requests combine authentication with per-operation role and ownership checks.

The endpoint functions are intentionally thin in some areas: they validate referenced records, run SQLAlchemy queries, commit changes, and return model objects for Pydantic response serialization. The document and chat endpoints delegate longer workflows to service modules.

### Schemas and database models are different layers

An API schema can reject data before the endpoint reaches the database. For example, `CourseCreate` checks lengths and fee bounds, while the `Course` model describes the PostgreSQL columns and relationships. A response schema can also omit internal model fields. For example, `UserRead` returns account details but not `hashed_password`.

Not every route uses a partial-update schema even when the HTTP method is `PATCH`. The course, student, and department update schemas require their editable fields again. API clients should check each request model rather than assume that `PATCH` means every field is optional.

### Service layer

| Module | What it does |
|---|---|
| `app/services/document_loader.py` | Checks the supplied file name, MIME type, and size; extracts PDF page text, DOCX paragraphs, or UTF-8 text. |
| `app/services/chunking.py` | Splits each extracted text block into overlapping word windows while carrying page metadata forward. |
| `app/services/embedding.py` | Loads the configured sentence-transformer model and converts text to normalized vectors. |
| `app/services/vector_store.py` | Searches eligible chunks, combines vector and keyword evidence, removes duplicate passages, and limits results. |
| `app/services/rag_service.py` | Coordinates document indexing and exposes retrieval to the chat service. |
| `app/services/prompt_builder.py` | Builds the instruction and context sent to the Groq provider. |
| `app/services/chat_service.py` | Coordinates retrieval, score filtering, provider selection, source construction, and optional persistence. |

These are ordinary synchronous Python calls in the request workflow. Although the upload endpoint is declared `async`, it runs text extraction, embedding, and database indexing in that request path; it is not a background-job queue.

## Two request traces

### Upload and index a handbook

```text
POST /api/v1/documents
  -> admin/staff dependency resolves current user
  -> request body is read in 64 KiB pieces
  -> extension, MIME type, and byte count are checked
  -> UUID-named file is written below UPLOAD_DIR
  -> KnowledgeDocument row is committed as processing
  -> extract_text returns (page, text) pairs
  -> chunk_pages returns (page, chunk text) pairs
  -> embed creates one vector per non-empty chunk
  -> KnowledgeChunk rows are committed
  -> document status is set to indexed
  -> DocumentRead is returned
```

The database row is committed before the indexing work begins. If extraction or indexing fails, the endpoint marks the row `failed` and stores an error string. This makes the failure visible in document listings and permits retry. The upload is stored locally, so the file path must remain available to the process for reindexing.

### Ask a question and save its answer

```text
POST /api/v1/chat {"message": "...", "session_id": null}
  -> get_current_user validates the bearer token
  -> answer_question rejects a blank message
  -> retrieve embeds the question and calls similarity_search
  -> chat_service filters matches by RETRIEVAL_MIN_SCORE
  -> provider answers from the remaining chunk text (or fixed no-answer)
  -> service creates or validates the user's ChatSession
  -> ChatMessage stores question, answer, and JSON source references
  -> response returns answer, sources, session_id, and message_id
```

The WebSocket route uses the same service function but has a different transport envelope. It accepts a message with `content` rather than `message`, sends event objects, and does not send partial answer tokens.

## Persistence, transactions, and side effects

SQLAlchemy sessions are opened through `get_db` for REST requests. Each endpoint/service decides when to commit. Indexing uses a transaction: it commits successful chunks and rolls the database transaction back if indexing raises an exception. The document endpoint then records the failure in a separate transaction.

File writes and database commits are separate systems; they cannot be rolled back together as one atomic transaction. A file can be left on disk if a failure occurs between writing it and completing the rest of the workflow. Likewise, document deletion commits the database deletion before unlinking the file. This is a practical local-storage implementation, not a fully managed object-storage workflow.

The `pool_pre_ping=True` engine option checks a pooled connection before SQLAlchemy reuses it. It does not make the database highly available or retry every failed query.

## Runtime configuration and external calls

`get_settings()` is cached with an LRU cache. Configuration changes require a process restart (or an explicit cache clear in code/tests). `get_embedding_model()` is also cached, so a process reuses the loaded model instead of loading a copy for each question or chunk.

The retrieval-only provider is local after the embedding model is available. Groq is a separate outbound network dependency. It receives the question and retrieved text, but not the full original file or unrelated database records through the code shown here.

## Static client behavior

The static client in `app/static/index.html` and `app/static/app.js` handles login/registration, stores the token, calls REST endpoints, and opens a WebSocket for assistant chat. It loads current user details to choose the management or student view. The `/admin.html`, `/staff.html`, and `/student.html` URL paths do not independently enforce or serve different page bundles; API authorization remains the actual security boundary.

## Operational meaning of health routes

The versioned health router and the root-level health handlers return `{"status": "ok"}`. At present, `/health/ready` does not open a database connection, check the vector extension, check model availability, or contact Groq. A successful response therefore means only that the handler ran, not that every feature dependency is ready.
