# Viva and interview preparation

The answers below describe the current code in this repository. They are intentionally written in straightforward terms. For endpoint details, see the [API reference](api_reference.md); for implementation flow, see [Architecture](architecture.md).

## 1. What does the project do?

It provides a small college operations API and a document-based question-answering assistant. Staff can maintain academic records and upload college documents. Authenticated users can ask questions; the assistant searches uploaded content and returns the relevant answer with source references. Students can also manage their own service requests and see their linked academic information on a dashboard.

## 2. What are the main technologies?

The server uses FastAPI, Pydantic schemas, SQLAlchemy, and PostgreSQL. PGVector stores and searches text embeddings. Alembic manages schema migrations. Passwords use bcrypt, and API sessions use JWT bearer tokens. The browser client is static HTML, CSS, and JavaScript.

## 3. Why separate API schemas from database models?

Database models describe how records are stored and related. Pydantic schemas describe the request and response shapes that clients can use. Keeping them separate makes it possible to validate inputs and avoid returning internal fields, such as a user's password hash.

## 4. How does authentication work?

The client submits an email and password as form data to `/api/v1/auth/login`. The server verifies the password hash and returns a signed JWT. Later requests send that JWT as a bearer token. The API decodes it and loads the user's database record. Tokens have an expiration time set by `ACCESS_TOKEN_EXPIRE_MINUTES`.

## 5. How are roles used?

The application has `admin`, `staff`, and `student` roles. Admins and staff can manage academic records and documents. Only admins can manage users through `/api/v1/users`. Students can access their linked profile, chat, and their own service requests. Route dependencies and endpoint ownership checks enforce these rules.

## 6. What does the admin bootstrap do?

On application startup, `ensure_admin` checks for the account identified by `ADMIN_EMAIL`. If it does not exist, the application creates an active admin user with the configured password hashed using bcrypt. The configured values are for local setup and must be replaced with private values before deployment.

## 7. What is RAG?

Retrieval-augmented generation means finding relevant information before answering a question. This app embeds the question, searches indexed document chunks, and then either returns those excerpts or sends them as context to Groq. It returns source metadata so a reader can trace the answer back to the file and chunk.

## 8. What are chunking and embeddings?

Chunking splits extracted document text into smaller pieces. The current default is 350 words per chunk with a 70-word overlap. An embedding model converts each chunk to a 384-number vector. The question is converted to a vector in the same way, allowing search to compare their meaning approximately.

## 9. How does retrieval rank passages?

For PostgreSQL, PGVector sorts candidate passages by cosine distance. The application converts that to a vector score and combines it with keyword overlap. The formula is 75% vector score and 25% keyword overlap, with a small exact-phrase bonus. It removes duplicate passage text, keeps at most `RETRIEVAL_TOP_K` chunks, and rejects chunks below `RETRIEVAL_MIN_SCORE`.

## 10. Does the system always call an AI model?

No. The default `retrieval_only` provider makes no external model call; it returns the retrieved excerpts. If `LLM_PROVIDER=groq` and `GROQ_API_KEY` is set, the app sends the question and retrieved context to Groq. If there are no sufficiently relevant matches, the chat service returns its fixed no-answer text without calling a provider.

## 11. How does the project avoid unsupported answers?

It limits the material passed to the answer provider to retrieved document passages, returns a no-answer response when no passage clears the relevance threshold, and returns the sources. The Groq prompt also asks the model to use only the supplied context. These controls reduce unsupported answers but cannot guarantee that a language model will always behave correctly, so important information should be checked against its source.

There is no separate human document approval feature in the current database. Indexed or processed documents can be searched.

## 12. Which file formats can be uploaded?

PDF, DOCX, TXT, and Markdown (`.md` or `.markdown`). PDF pages are extracted individually, but DOCX and text files do not carry page metadata in this implementation. There is no OCR for scanned image PDFs.

## 13. Why use PostgreSQL and PGVector?

PostgreSQL stores the application's relational records. PGVector adds a 384-dimensional vector column and cosine-distance search for knowledge chunks. Course details are stored as JSONB. The schema and migration therefore rely on PostgreSQL features.

## 14. How are chat conversations stored?

Each saved conversation has a `ChatSession` row linked to its user. Each question and response is saved as a `ChatMessage`, along with source references encoded as JSON text. When the request does not supply a session ID, the service creates a session. A supplied session must belong to the current user.

## 15. What is the difference between REST and WebSocket chat?

REST chat uses a normal HTTP POST request and returns one JSON response. WebSocket chat keeps a connection open, sends `ready` and `processing` events, then sends one complete answer event. The current WebSocket implementation does not stream individual answer tokens.

## 16. How do database migrations work?

Alembic stores versioned schema changes. `alembic upgrade head` applies the repository's migration to the configured database. The current test fixture does not run Alembic; it creates and drops tables directly from SQLAlchemy metadata. Integration tests also require a disposable PostgreSQL database because they drop tables.

## 17. What does the test suite cover?

Unit tests check accepted upload formats and size checks, chunk/page behavior, embedding dimension and normalization, hybrid scores, password hashing, JWT expiration, and role checks. Integration tests exercise registration/login, permissions, academic CRUD, enrollment status transitions, service requests, the dashboard, WebSocket authentication, chat history, and RAG source retrieval. PostgreSQL integration tests are skipped unless `TEST_DATABASE_URL` is set to PostgreSQL.

## 18. What are important limitations?

- The baseline migration and current Department model disagree on whether `departments.code` can be null.
- There is no OCR for image-only PDFs and no malware scanning in the upload flow.
- The default retrieval-only answer is a list of excerpts, not a generated summary.
- Groq output depends on an external service and prompt-following is not guaranteed.
- Health readiness endpoints currently return a fixed success value without checking PostgreSQL.
- The browser keeps bearer tokens in local storage, and the WebSocket token is in the URL query string.
- The integration fixture is destructive to its configured test database.
- The repository's `Test_knowledge_Base.md` is sample text and is not an authoritative college handbook.

## 19. What is a typical end-to-end question flow?

1. An admin or staff member uploads a supported document.
2. The application extracts and chunks the text, embeds each chunk, and saves the document and chunks.
3. A user logs in and sends a chat question with a bearer token.
4. The question is embedded and compared with eligible document chunks.
5. The score threshold filters weak matches.
6. The chosen answer provider returns the response, or the service returns the fixed no-answer message.
7. The API responds with source references and saves the message in the user's chat session.

## 20. What is the difference between cosine distance and the final retrieval score?

Cosine distance comes from comparing the question vector with a stored passage vector. The code converts it to a vector score with `1 - distance`. Then it may blend that vector score with keyword overlap and an exact-question phrase bonus. The configured minimum threshold is applied to this final blended score, not directly to the raw cosine distance.

## 21. Does the system compare every chunk with every question?

On PostgreSQL, PGVector first retrieves a bounded set of candidates ordered by cosine distance. Python then reranks those candidates using keyword overlap and removes duplicate text. The current migration does not create a dedicated approximate vector index. The fallback for other SQLAlchemy dialects scans chunks and computes cosine similarity in Python.

## 22. What does `RETRIEVAL_TOP_K` control?

It controls the number of unique chunks returned from similarity search before the chat service applies the minimum-score filter. It is not the number of documents, and it does not guarantee that many sources will appear in the answer: fewer passages can remain after filtering.

## 23. What does `RETRIEVAL_MIN_SCORE` mean?

It is a cutoff for the hybrid ranking score. It is not a probability or a percentage of confidence. Raising it makes the assistant more selective and can cause it to answer with the fixed no-answer response more often. Lowering it can include less relevant passages.

## 24. Why can a PDF source have a page number while a DOCX source does not?

The PDF extractor reads each page and records its 1-based page number. DOCX, TXT, and Markdown extraction returns one combined text block without page boundaries, so their chunk sources use `null` for `page_number`.

## 25. What happens when indexing fails?

The indexing service rolls back its database transaction and raises the error. The document endpoint then records the document as `failed` with an `error_message`. The upload/reindex endpoint returns `422`. Staff can inspect the document listing and retry one file or use the batch endpoint for `pending` and `failed` files.

## 26. Is document indexing a background job?

No. The upload request performs extraction, embedding, and database writes before it returns. There is no queue or worker process in the current repository. Large uploads can therefore take a long time and use memory/CPU during the HTTP request.

## 27. What is stored in PostgreSQL, and what is stored on disk?

PostgreSQL stores user and college records, document metadata, extracted chunks, vectors, sessions, and messages. Uploaded original files are stored under `UPLOAD_DIR` on the local filesystem. Reindexing needs that file to still exist at the saved path.

## 28. Does the upload endpoint prove that a file is safe?

No. It checks extension, a reported MIME type, and size. It does not scan for malware, verify the file signature, OCR images, or review the information for accuracy. Production systems need additional controls suitable for their threat model and privacy obligations.

## 29. What is the role of Pydantic in the request path?

Pydantic validates request data against schemas before the endpoint uses it. It checks types and declared constraints such as lengths, valid email addresses, fee ranges, and allowed status strings. Endpoint logic then checks database-dependent rules such as uniqueness, ownership, and whether a related record exists.

## 30. Why is the integration test database dangerous to reuse?

The fixture explicitly drops tables before creating them and drops them again at the end. This gives each test run a clean schema, but destroys any data in the configured database. `TEST_DATABASE_URL` must point to a database created only for tests.

## 31. Does `/health/ready` verify that the application can answer chat questions?

No. It returns `{"status":"ok"}` without checking the database, PGVector, the embedding model, or Groq. It only confirms that the route handler responded.

## 32. What should be checked when a source-backed answer looks wrong?

Open the referenced document and inspect the cited chunk. Confirm the document is current and trustworthy, the extraction preserved the relevant text, and the retrieved passage actually supports each answer statement. The source metadata helps with verification but does not guarantee correctness.

## 33. Can students create their own login and profile?

Yes. The public registration endpoint creates both a `User` with role `student` and a linked `Student` profile. The profile link is important: the dashboard and student-owned request checks find the profile through `user_id`, not by matching the account email.

## 34. Why is the user database ID not placed directly in all routes as trusted input?

The API derives identity from a signed JWT and then uses the resolved user's database ID. For ownership-sensitive operations, it compares the requested record or session with that identity. Trusting a client-supplied ID alone would allow a caller to ask for another person's records.

## 35. What are the principal next steps for a production version?

At minimum: use managed secrets and a production-grade database, add readiness checks, review authentication and token storage, protect WebSocket credentials, add upload scanning and durable file storage, add migrations for model/schema gaps, move indexing to a controlled worker for large files, build a reviewed knowledge approval process, and evaluate retrieval/answer quality using representative documents and questions.
