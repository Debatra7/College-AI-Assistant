# Database models and migrations

The application uses SQLAlchemy ORM models with PostgreSQL as its expected database. PGVector provides the vector type used by document search. The model declarations are in `app/db/models/`, and the current migration is `alembic/versions/0001_baseline.py`.

## Model map

```text
Department 1 ---- many Course 1 ---- many Enrollment many ---- 1 Student
                                                              |
                                                              +---- many ServiceRequest
                                                              |
User 1 ---- Student profile (ORM one-to-one relationship)     |
  |
  +---- many ChatSession 1 ---- many ChatMessage
  |
  +---- may upload KnowledgeDocument 1 ---- many KnowledgeChunk
```

The association between students and courses is represented by `Enrollment`, rather than a direct many-to-many table with no extra fields. An enrollment stores its status and timestamps.

## Tables and important fields

### `users`

Stores login identity:

- `id`, unique `email`, `full_name`, and `hashed_password`
- `role` (`admin`, `staff`, or `student`)
- `is_active`
- ORM relationships to a student profile and chat sessions

Password hashes are stored, not raw passwords. API response schemas do not expose `hashed_password`.

### `students`

Stores the student-facing profile:

- `id`, unique `roll_number`, `name`, and unique `email`
- Optional `semester` and text `profile`
- Optional `user_id` linking the profile to a login account
- Relationships to enrollments and service requests

Registration creates both a user and a linked student profile. Staff can also create student records independently.

The ORM describes the `User.student` relationship as one-to-one, but the migration does not add a unique database constraint to `students.user_id`. Code that creates or links records should not assume the database itself prevents multiple student rows from referencing the same user.

### `departments` and `courses`

A department has a unique name and code. A course belongs to a department and stores:

- Unique `code`, `title`, and `duration`
- Optional `details` as PostgreSQL `JSONB`
- Optional `fees` as a numeric value with 12 total digits and 2 decimal places
- `department_id` foreign key

Course details commonly include eligibility, number of seats, mode, objective, syllabus, and career paths. The schema also permits additional JSON fields.

The model declares a department code as non-null. The baseline migration currently creates its `code` column as nullable even though the API requires a code. This is a schema mismatch in the existing initial migration; take it into account when creating or inspecting databases rather than assuming the migration and model declarations are identical.

### `enrollments`

Each row links one student to one course:

- `student_id`, `course_id`, and `status`
- `enrolled_at`, `updated_at`, and optional text `meta_data`
- A unique constraint on the pair (`student_id`, `course_id`)

New enrollments have status `pending`. The API controls allowed status transitions; see [the API reference](api_reference.md#enrollments).

### `service_requests`

Stores requests made for student services:

- `student_id`, `request_type`, optional `details`, and `status`
- `created_at`, `updated_at`, and optional `resolved_by` user ID

New records default to `pending`. The API applies role and ownership rules. The `resolved_by` column is a foreign key to `users`.

### `knowledge_documents` and `knowledge_chunks`

`knowledge_documents` tracks the original uploaded file: title, original filename, MIME content type, local storage path, size, uploader, processing status, error message, optional text `meta_data`, and creation time.

`knowledge_chunks` stores extracted pieces of text:

- `document_id` foreign key, with delete cascade
- `chunk_index`, text, optional page number
- `embedding` with PostgreSQL `Vector(384)` type

Deleting a document through the ORM removes its related chunks. The upload itself is stored in the local filesystem, not in PostgreSQL.

### `chat_sessions` and `chat_messages`

A session belongs to a user and has a title and creation time. A message belongs to a session and stores:

- The user's `question` and the assistant's `answer`
- `source_references` as JSON-serialized text (the SQL column is `Text`, not JSONB)
- Creation time

The ORM cascades message deletion when a session is deleted. The API also supports deleting one message.

## Database engine and sessions

`app/db/session.py` creates the SQLAlchemy engine from `DATABASE_URL`, with `pool_pre_ping=True`. `get_db` opens a session for a request and closes it when the request ends. The database URL defaults to a local PostgreSQL connection in `app/core/config.py`.

PostgreSQL is required for the expected production schema because the course details use PostgreSQL `JSONB` and chunk embeddings use PGVector. The migration enables the `vector` extension with `CREATE EXTENSION IF NOT EXISTS vector`; the database role used for migration must be allowed to create or use the extension.

## Applying and changing migrations

Apply the current schema to a database configured by `DATABASE_URL`:

```powershell
alembic upgrade head
```

For a future model change, update the SQLAlchemy model and create a migration:

```powershell
alembic revision --autogenerate -m "describe the schema change"
```

Review the generated migration before applying it. Autogeneration is not a substitute for checking database-specific types, constraints, data migration needs, or differences from existing schemas.

To undo the latest migration in a development database:

```powershell
alembic downgrade -1
```

The current revision is an initial baseline (`0001_baseline`) with no parent revision. Its downgrade drops the application tables; never run a destructive downgrade against data you need without a verified backup and an explicit recovery plan.

## Integration-test database

The `tests/conftest.py` integration fixture reads `TEST_DATABASE_URL`. It requires a PostgreSQL URL, enables the vector extension, and then drops and recreates tables using `Base.metadata`. It removes those tables again after the test. This fixture is destructive by design and does not apply Alembic migrations.

Use only a disposable test database for `TEST_DATABASE_URL`. Do not point it at development, staging, or production data.

## Column-level reference

The following describes the SQLAlchemy model and the baseline migration together. Where they do not agree, the difference is called out rather than hidden.

| Table | Columns and model meaning |
|---|---|
| `users` | `id` primary key; `email` unique and indexed; `full_name`; `hashed_password`; `role` (model default `student`); `is_active` (model default `true`). |
| `students` | `id`; unique/indexed `roll_number`; `name`; unique/indexed `email`; nullable `semester`; nullable text `profile`; nullable foreign key `user_id`. |
| `departments` | `id`; unique/indexed `name`; `code` is unique/indexed in the migration. The ORM requires a non-null code, while the baseline migration permits null. |
| `courses` | `id`; unique/indexed `code`; `title`; `duration`; nullable JSONB `details`; nullable `Numeric(12,2)` `fees`; required foreign key `department_id`. |
| `enrollments` | `id`; foreign keys `student_id` and `course_id`; status (model default `pending`, migration server default `pending`); nullable `enrolled_at` and `updated_at` timestamps; nullable text `meta_data`; unique pair constraint. |
| `service_requests` | `id`; `student_id` foreign key; `request_type`; nullable text `details`; status (default `pending`); `created_at` and `updated_at`; nullable `resolved_by` foreign key to `users`. |
| `knowledge_documents` | `id`; `title`; `filename`; `content_type`; `storage_path`; `size_bytes`; nullable `uploader_id`; status (model default `pending`); nullable `error_message` and text `meta_data`; `created_at`. |
| `knowledge_chunks` | `id`; `document_id` foreign key with `ON DELETE CASCADE`; `chunk_index`; text; required `Vector(384)` embedding; nullable page number. |
| `chat_sessions` | `id`; required `user_id` foreign key with `ON DELETE CASCADE`; title (default `New conversation`); creation time. |
| `chat_messages` | `id`; required `session_id` foreign key with `ON DELETE CASCADE`; question; answer; text `source_references` with JSON text default `[]`; creation time. |

The ORM model may provide Python-side defaults while the migration provides a server-side default. These are not always interchangeable: a server-side default is applied by the database when an insert omits a column, while a Python-side default is applied by SQLAlchemy when it constructs the insert.

## Uniqueness, relationships, and delete behavior

The code relies on both explicit endpoint checks and database constraints:

- User email, student roll number, student email, department name/code, and course code are unique.
- One enrollment per student/course pair is enforced by a unique constraint, as well as an API pre-check.
- The endpoint refuses to delete a department that still has courses.
- The endpoint refuses to delete a course that still has enrollments.
- The endpoint refuses to delete a student that still has enrollments or service requests.
- Knowledge chunks are children of a document; deleting the document cascades to its chunks.
- Chat messages are children of a session; the ORM relationship cascades deletion to messages.
- A user deletion cascades to that user's chat sessions through the ORM relationship and the chat-session foreign key.

The current endpoints do not implement a general-purpose cascading delete for academic records. They check for selected related rows and return `409` instead. Database foreign keys provide another layer of protection if a caller bypasses the endpoint.

## Why use JSONB for course details?

Course-specific information can differ from one course to another. The `details` column stores a JSON object so fields such as eligibility, seats, syllabus, and career paths can vary without adding a database column for each one. The Pydantic `CourseDetails` schema allows extra keys, so clients can store additional JSON properties.

This flexibility also means the application does not enforce a single complete shape for every course. Fields such as `seats` are validated when they use the known field name, but extra keys are not given the same typed validation.

## Files versus database rows

The database keeps the file's metadata and filesystem path, while the original file bytes live under `UPLOAD_DIR`. A chunk stores extracted text and its vector, so retrieval does not reopen the source file for each question. Reindexing does reopen the file at `storage_path`; moving or deleting the file outside the application can therefore make reindexing fail.

Deleting a document first deletes and commits the database row. The endpoint then removes the file at `storage_path`. A filesystem unlink failure can occur after the database deletion has succeeded; database and filesystem operations are not one transaction.

## Migration and model drift

The current baseline is a one-revision schema, not a sequence of historical migrations for each feature. The migration contains the application tables as they currently existed when the baseline was written. It is not automatically regenerated on application startup.

When checking a database, compare:

1. The SQLAlchemy models in `app/db/models/`.
2. The migration file(s) in `alembic/versions/`.
3. The actual database schema and the Alembic revision recorded in `alembic_version`.

For this project, the known mismatch is the department code nullability. The API requires the field, but an existing database created by the baseline can allow it to be null through direct SQL. If correcting this, create a new forward migration that checks and resolves existing null values before adding `NOT NULL`; do not silently edit an already-applied baseline in a shared database.
