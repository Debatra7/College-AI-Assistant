# College AI Assistant

College AI Assistant is a FastAPI application for basic college records, student service requests, and a document-grounded question-answering assistant. It includes a small browser interface, a versioned REST API, and a WebSocket endpoint for chat.

The project has two main parts:

1. **College operations:** departments, courses, students, course enrollments, user accounts, and service requests.
2. **Document question answering:** staff upload college documents. The application extracts and indexes their text, then uses that text to answer authenticated users' questions and returns references to the matching documents.

This repository describes the behavior of the current code. It is a development project, not a production-ready student information system. Review the security notes below before using real student data.

## What the application can do

- Register student accounts and create a linked student profile.
- Log in with a password and receive a JWT bearer token.
- Restrict administrative routes by role: `admin`, `staff`, or `student`.
- Create, list, update, and delete departments, courses, students, and enrollments.
- Let students create, view, and delete their own service requests; staff and admins can process requests.
- Upload PDF, DOCX, TXT, and Markdown files, extract their text, and index the text for search.
- Search indexed content using embeddings plus keyword overlap.
- Answer chat questions using retrieved content. The default provider returns excerpts; optional Groq configuration asks a language model to form an answer from those excerpts.
- Save chat sessions, answers, and document references for authenticated users.
- Serve a browser interface and expose automatically generated API documentation.

The assistant does not have a separate approval workflow. Search uses documents whose status is `indexed` or `processed`; uploading and successfully indexing a document makes it available to chat.

## Repository map

```text
app/
  api/v1/endpoints/    REST endpoint implementations
  core/                Environment settings and authentication helpers
  db/                  SQLAlchemy setup and database models
  llm/                 Default excerpt provider and optional Groq provider
  schemas/              Pydantic request and response shapes
  services/             Upload parsing, chunking, embeddings, search, and chat
  static/               Browser interface (HTML, CSS, JavaScript)
  websocket/            WebSocket chat message handler
alembic/                Database migration configuration and revisions
docs/                   Detailed technical documentation
tests/                  Unit and PostgreSQL integration tests
Test_knowledge_Base.md  Sample college-information text; not verified policy
```

For more detail, see [the architecture guide](docs/architecture.md), [the API reference](docs/api_reference.md), [the authentication guide](docs/authentication.md), [the database guide](docs/database.md), and [the RAG guide](docs/rag_system.md).

## Requirements

- Python version supported by the installed packages (Python 3.10 or later is recommended for the type syntax used in this code).
- PostgreSQL with the PGVector extension available to the database user.
- The packages in `requirements.txt`.
- Internet access the first time the sentence-transformer model is downloaded. Groq access is only needed if the optional Groq provider is enabled.

The vector column has 384 dimensions. The configured default embedding model, `sentence-transformers/all-MiniLM-L6-v2`, produces vectors of that size.

## Run locally (Windows PowerShell)

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` before starting the application. In particular:

- Set `DATABASE_URL` to a PostgreSQL database where the PGVector extension can be enabled.
- Replace `JWT_SECRET_KEY` with a long, private random value.
- Set a private `ADMIN_EMAIL` and strong `ADMIN_PASSWORD`.

Create the schema and start the server:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

The application creates the admin account from `ADMIN_EMAIL` and `ADMIN_PASSWORD` during startup if an account with that email does not already exist. The default values in configuration are for development only; never use them on a public server.

Open these local addresses:

- Browser interface: `http://127.0.0.1:8000/` (also served at `/chat`)
- Interactive REST API docs: `http://127.0.0.1:8000/docs`
- REST health check: `http://127.0.0.1:8000/api/v1/health`
- Root health check: `http://127.0.0.1:8000/health`

The root paths `/`, `/chat`, `/admin.html`, `/staff.html`, and `/student.html` all serve the same single-page HTML file. The signed-in user's role controls which interface sections are available.

## Configuration

Settings are read from environment variables or `.env` by `app/core/config.py`. `.env.example` lists the values supplied with this repository. See the [configuration section in the authentication guide](docs/authentication.md#configuration) and the [RAG configuration section](docs/rag_system.md#configuration) for details.

Important settings include:

| Variable | Purpose | Default in the example |
|---|---|---|
| `APP_NAME` | FastAPI application title | `College AI Assistant` |
| `APP_ENV` | Environment label | `development` |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection URL | Local `college` database |
| `JWT_SECRET_KEY` | Secret used to sign access tokens | Placeholder; replace it |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime | `60` |
| `UPLOAD_DIR` | Directory for uploaded original files | `app/data/storage` |
| `MAX_UPLOAD_SIZE_MB` | Maximum accepted upload size | `10` |
| `LLM_PROVIDER` | Answer provider (`retrieval_only` or `groq`) | `retrieval_only` |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional Groq credentials and model | No key; `openai/gpt-oss-20b` |
| `EMBEDDING_MODEL` | Sentence-transformer model name | `sentence-transformers/all-MiniLM-L6-v2` |
| `RETRIEVAL_TOP_K` | Number of chunks returned from search before thresholding | `4` |
| `RETRIEVAL_MIN_SCORE` | Minimum hybrid score for a chunk to be used | `0.15` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Credentials for the environment-configured admin login | Set in `.env.example` |

Settings are cached for the lifetime of a Python process. Restart the server after changing `.env`.

## Tests

Run all tests with:

```powershell
pytest -q
```

The unit tests cover document validation, chunking, embeddings, hybrid scoring, password hashing, JWTs, and role checks. Integration tests use PostgreSQL and are skipped unless `TEST_DATABASE_URL` points to a PostgreSQL test database.

**Important:** the integration fixture drops and recreates tables in `TEST_DATABASE_URL`. Point it only at a disposable database. Do not set it to a database containing data you need. The fixture creates tables from SQLAlchemy metadata; it does not test the Alembic upgrade path.

## First-use walkthrough

This sequence helps check the main path from starting the server to asking a question:

1. Start PostgreSQL and make sure the database named in `DATABASE_URL` exists.
2. Apply the migration with `alembic upgrade head`.
3. Start the server and open `/docs`.
4. Log in using the admin account configured in your private `.env`. The login request uses URL-encoded form fields, with the email in the `username` field.
5. In Swagger UI, use **Authorize** and enter the configured username and password when it opens the OAuth2 login form. For direct API calls, copy `access_token` from the login response and send it as `Authorization: Bearer <access-token>`.
6. Create a department, then create a course linked to that department. Use a student registration or create a student record, then create an enrollment linking that student and course.
7. Upload a small text or Markdown file containing non-sensitive sample facts through `POST /api/v1/documents`.
8. Confirm the document response has status `indexed`.
9. Send a question that can be answered from the uploaded file using `POST /api/v1/chat`. Read the returned `sources` to see which document and text chunk were used.

The browser app provides the same major tasks through role-specific sections. It does not replace the API contract: request validation, roles, and ownership checks are enforced by the server.

## What happens when chat cannot answer?

The chat service compares the question to indexed passages. If no passage meets `RETRIEVAL_MIN_SCORE`, it returns a fixed no-answer response with an empty source list. This is different from the default `retrieval_only` provider's own empty-context message: the chat service normally avoids calling a provider when there are no qualifying matches.

If a document is missing from search, check that its status is `indexed` or `processed`, that it contains extractable text, and that your question uses terms or wording present in the file. See [RAG troubleshooting](docs/rag_system.md#troubleshooting) for more checks.

## Development troubleshooting

| Symptom | Likely cause and next check |
|---|---|
| Server cannot connect to PostgreSQL | Check that the database is running and `DATABASE_URL` points to the right host, port, database, and credentials. |
| Migration fails while creating `vector` | Check that PGVector is installed for the PostgreSQL server and that the migration's database role can create the extension. |
| Integration tests skip | Set `TEST_DATABASE_URL` to a disposable PostgreSQL database URL. The tests intentionally skip when it is not PostgreSQL. |
| Integration tests fail during setup | Confirm the test database is disposable and that the URL is correct. The fixture drops/recreates tables; do not point it at useful data. |
| First request involving chat takes a long time | The embedding model may be loading or downloading its weights for the first time. |
| Groq chat returns an error | Check `LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, network access, and the provider response. If Groq is selected with no key, the app uses retrieval-only instead. |
| Document stays failed | Inspect `error_message` in the document response/list. Confirm the extension, content type, size, file readability, and whether the file contains extractable text. |

## Data and security notes

- Do not commit `.env` or share its secrets. `.gitignore` excludes local environment files.
- The built-in configuration has development fallback values. A production deployment must provide strong secrets and credentials explicitly.
- Passwords are bcrypt-hashed. Bcrypt accepts at most 72 input bytes; the current helper truncates longer UTF-8 passwords to that byte limit.
- The browser stores its bearer token in `localStorage`. Use HTTPS for deployed sites and consider the risks of script access to local storage.
- WebSocket authentication sends the bearer token in the URL query string (`/ws/chat?token=...`). Use `wss://` in production and avoid logging full URLs.
- Uploaded files are stored on local disk. Deleting a document removes its database record and then its stored file.
- Use synthetic data for development. Do not upload real identity documents, marksheets, passwords, private records, or other sensitive material without a suitable security, privacy, and retention review.
- `Test_knowledge_Base.md` is a sample corpus. Its college names, dates, fees, contacts, and policies are not verified facts. Do not use it as an official source.

## Known gaps before production use

The current code is a learning/development application. It does not yet provide a complete production security or operations design. In particular:

- The health readiness endpoint does not test PostgreSQL connectivity.
- There is no role-management workflow for disabling accounts or revoking issued tokens.
- The browser stores bearer tokens in `localStorage`, and WebSocket authentication places a token in the URL.
- Uploaded files are written to local disk; storage is not replicated or malware-scanned by this code.
- The baseline migration and the current Department model disagree about nullability of the department code.
- Integration tests create/drop tables from model metadata rather than verifying the Alembic migration.
- The knowledge base has no review/approval workflow, OCR, retention controls, or answer-quality evaluation harness.

Review these gaps and the detailed guides before exposing the service to users or using real student information.

## Documentation index

- [Architecture and request flow](docs/architecture.md)
- [REST and WebSocket API reference](docs/api_reference.md)
- [Authentication and roles](docs/authentication.md)
- [Database models and migrations](docs/database.md)
- [Document processing and RAG chat](docs/rag_system.md)
- [Viva and interview preparation](docs/viva_preparation.md)
