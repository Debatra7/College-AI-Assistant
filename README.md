# AI Powered College Knowledge and Student Service Assistant

An independent college management and student helpdesk system built with Python, FastAPI, SQLAlchemy, PostgreSQL-compatible migrations, and Retrieval Augmented Generation (RAG).

The application combines structured college operations with an assistant that answers questions from approved college documents. When the knowledge base has no relevant information, the assistant returns a clear no-answer response instead of guessing.

## Features

- JWT authentication, password hashing, and role-based access for admin, staff, and student users.
- Department, course, student, enrollment, and service-request APIs.
- Unique course codes, unique student identifiers, enrollment relationship checks, and status validation.
- Upload and validation of PDF, DOCX, TXT, and Markdown documents.
- Text extraction, page-aware chunking, local embeddings, vector persistence, and similarity search.
- Grounded REST and WebSocket chat with source document metadata.
- Saved chat responses include database session/message identifiers so the browser can keep realtime history in sync.
- Retrieval-only mode by default, with optional Groq generation.
- Alembic migrations, focused tests, and PostgreSQL with PGVector.

## Architecture

```text
Question -> Embedding -> Similarity Search -> Approved Chunks -> LLM -> Answer + Sources
```

Documents follow this pipeline:

```text
Upload -> Validate -> Extract -> Chunk -> Embed -> Store -> Retrieve
```

The default retrieval-only provider returns matching approved excerpts directly. Set `LLM_PROVIDER=groq` and provide `GROQ_API_KEY` to use Groq with the retrieved context.

## Project Structure

```text
app/
	api/v1/endpoints/     FastAPI routes
	core/                 Configuration, logging, and security
	db/models/            SQLAlchemy entities and relationships
	schemas/              Pydantic request and response models
	services/             Extraction, chunking, retrieval, RAG, and chat logic
	llm/                  Retrieval-only and Groq providers
	websocket/            WebSocket chat handler
	static/               Browser chat page
alembic/                Database migrations
tests/                  Unit and integration tests
```

## Local Setup

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python.exe -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

The application and test database use PostgreSQL with the PGVector extension. Database connections validate pooled connections before use, which helps RAG requests recover from stale PostgreSQL connections. Set `TEST_DATABASE_URL` to a disposable PostgreSQL database before running integration tests. Secrets and API keys belong in `.env`; only `.env.example` is committed.

Open the following URLs after starting the server:

- Swagger UI: `http://localhost:8000/docs`
- Browser chat: `http://localhost:8000/chat`
- Health check: `http://localhost:8000/api/v1/health`

## API

All REST endpoints are versioned under `/api/v1`:

| Module              | Purpose                                 |
| ------------------- | --------------------------------------- |
| `/auth`             | Registration, login, and current user   |
| `/departments`      | Department management                   |
| `/courses`          | Course management                       |
| `/students`         | Student management                      |
| `/enrollments`      | Enrollment creation and status updates  |
| `/service-requests` | Student requests and staff processing   |
| `/student/dashboard`| Student's own profile, courses, requests |
| `/documents`        | Approved document upload and indexing   |
| `/chat`             | Authenticated grounded chat and history |
| `/health`           | Application health                      |

Academic administration routes require an admin or staff JWT. Students can use the chatbot and create or view only their own service requests. Document uploads require admin or staff access.

## Configuration

Copy `.env.example` to `.env` and adjust the values as needed:

```env
APP_NAME=College AI Assistant
APP_ENV=development
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/college
JWT_SECRET_KEY=replace-with-a-long-random-secret
ACCESS_TOKEN_EXPIRE_MINUTES=60
LOG_LEVEL=INFO
UPLOAD_DIR=app/data/storage
MAX_UPLOAD_SIZE_MB=10
LLM_PROVIDER=retrieval_only
GROQ_API_KEY=
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

Never commit `.env`, database passwords, JWT secrets, or provider keys. Use synthetic student data only.

## Database

Apply all migrations with:

```powershell
alembic upgrade head
```

The API runs locally with uvicorn on port `8000` against PostgreSQL with the PGVector extension.

## Testing

Run the complete test suite with:

```powershell
pytest -q
```

The tests cover upload validation, chunking, normalized embeddings, and the health endpoint. A clean-database smoke test should also verify migrations, authentication, document processing, source-backed chat, and the browser page.

## Security and Grounding

- Passwords are stored as salted hashes, never plain text.
- JWT secrets and provider keys are loaded from environment variables.
- Protected endpoints validate authentication, role, and ownership where applicable.
- Chat context comes only from processed approved documents.
- Questions with no relevant retrieved context receive a no-answer response.
- Real identity documents, marksheets, credentials, and private college data must not be uploaded.

## Roadmap

Future extensions may include notices, academic calendars, hybrid retrieval, streaming responses, CI, and deployment automation.
