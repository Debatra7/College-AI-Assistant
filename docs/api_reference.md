# REST and WebSocket API reference

The REST API is mounted below `/api/v1`. Unless an endpoint is described as public, send a JWT access token in this header:

```http
Authorization: Bearer <access-token>
```

JSON request bodies use `Content-Type: application/json`. Login uses form fields. Document upload uses `multipart/form-data`.

The API's interactive documentation is served by FastAPI at `/docs` while the application is running. It is the most direct way to inspect the generated schemas.

## Roles used in this reference

- **Public:** no token is required.
- **Authenticated:** any active user with a valid token.
- **Admin/staff:** users whose role is `admin` or `staff`.
- **Admin:** users whose role is `admin`.
- **Student-owned:** a student can access only their own linked student record or requests, as described below.

## Authentication

| Method | Path | Access | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Create a student login and linked student profile. |
| `POST` | `/api/v1/auth/login` | Public | Verify login form fields and return a bearer token. |
| `GET` | `/api/v1/auth/me` | Authenticated | Return the current user's public profile. |

### Register a student

`POST /api/v1/auth/register`

```json
{
  "email": "student@example.edu",
  "full_name": "A Student",
  "password": "a-longer-password",
  "roll_number": "CS-2026-001"
}
```

The password must contain 8 to 128 characters. The email must be a valid email address. Registration always creates a `student` role and a linked student profile. A repeated user email, student email, or roll number returns `409 Conflict`. A successful response is `201 Created` and includes `id`, `email`, `full_name`, `role`, `is_active`, and `student_id`.

### Log in

`POST /api/v1/auth/login` accepts `application/x-www-form-urlencoded`, not a JSON body. The username field contains the account email:

```text
username=student@example.edu
password=a-longer-password
```

Successful response:

```json
{
  "access_token": "<signed-jwt>",
  "token_type": "bearer"
}
```

Use the token in the `Authorization` header for protected REST routes. See [Authentication and authorization](authentication.md) for token expiry and admin setup.

## Health checks

| Method | Path | Access | Result |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | `{"status":"ok"}` |
| `GET` | `/api/v1/health/live` | Public | `{"status":"ok"}` |
| `GET` | `/api/v1/health/ready` | Public | `{"status":"ok"}` |

The same three checks are also available without the API prefix (`/health`, `/health/live`, `/health/ready`). They currently return a static success response; they do not verify database readiness.

## Academic records

Every endpoint in this section requires `admin` or `staff`.

### Departments

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/departments` | Create; `201`. |
| `GET` | `/api/v1/departments` | List, ordered by name. |
| `GET` | `/api/v1/departments/{department_id}` | Get one; `404` if absent. |
| `PATCH` | `/api/v1/departments/{department_id}` | Update name and code; `404` if absent. |
| `DELETE` | `/api/v1/departments/{department_id}` | Delete; `204`. Fails with `409` while courses still refer to it. |

Create and update bodies contain both `name` (2-120 characters) and `code` (2-20 characters). Department names and codes must be unique; a duplicate returns `409`.

### Courses

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/courses` | Create; `201`. |
| `GET` | `/api/v1/courses` | List, ordered by course code. |
| `GET` | `/api/v1/courses/{course_id}` | Get one; `404` if absent. |
| `PATCH` | `/api/v1/courses/{course_id}` | Replace the editable course fields; `404` if absent. |
| `DELETE` | `/api/v1/courses/{course_id}` | Delete; `204`. Fails with `409` while enrollments refer to it. |

Both create and update require `code`, `title`, `duration`, and `department_id`. `fees` and `details` are optional on both:

```json
{
  "code": "BIO101",
  "title": "Introduction to Biology",
  "duration": "One year",
  "department_id": 1,
  "fees": 12500.00,
  "details": {
    "eligibility": "12th with Biology",
    "seats": 60,
    "mode": "Offline",
    "objective": "An introduction to biological science",
    "syllabus": "Cell biology and ecology",
    "career_paths": ["Research assistant"],
    "additional_field": "Extra JSON fields are allowed"
  }
}
```

`fees` and `details` may be `null` or omitted. `details` is stored as PostgreSQL JSONB. The schema defines common fields such as `eligibility`, positive `seats`, `mode`, `objective`, `syllabus`, and `career_paths`, and allows extra fields. An unknown department returns `404`; duplicate course codes return `409`.

### Students

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/students` | Create a student record; `201`. |
| `GET` | `/api/v1/students` | List, ordered by roll number. |
| `GET` | `/api/v1/students/{student_id}` | Get one; `404` if absent. |
| `PATCH` | `/api/v1/students/{student_id}` | Update student fields; `404` if absent. |
| `DELETE` | `/api/v1/students/{student_id}` | Delete; `204`. Fails with `409` if the student has enrollments or service requests. |

Create and update accept `roll_number`, `name`, and `email`, plus optional `semester`, `profile`, and `user_id`. The update schema requires the main fields again; this `PATCH` route does not accept a partial body. Roll number and email must be unique. If provided, `user_id` must point to a user.

### Enrollments

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/enrollments` | Enroll a student in a course; `201`. |
| `GET` | `/api/v1/enrollments` | List enrollments. |
| `GET` | `/api/v1/enrollments/{enrollment_id}` | Get one; `404` if absent. |
| `PATCH` | `/api/v1/enrollments/{enrollment_id}` | Change status; `400` for a forbidden transition. |
| `DELETE` | `/api/v1/enrollments/{enrollment_id}` | Delete; `204`. |

Create body: `{"student_id": 1, "course_id": 2}`. A student can have only one enrollment row per course; attempting a duplicate returns `409`. New rows start with status `pending`.

Allowed status changes are:

```text
pending   -> active or dropped
active    -> completed or dropped
completed -> no further status
dropped   -> no further status
```

## Service requests

All service-request routes require a valid token. Staff and admins can list all requests and update their status. Student users see only their own requests and can only create, view, or delete requests linked to their own student profile.

| Method | Path | Access and result |
|---|---|---|
| `POST` | `/api/v1/service-requests` | Authenticated. Create; `201`. Students may create only for themselves. |
| `GET` | `/api/v1/service-requests` | Authenticated. Students receive their own requests; staff/admin receive all. |
| `GET` | `/api/v1/service-requests/{request_id}` | Authenticated. A student asking for another student's request receives `403`. |
| `PATCH` | `/api/v1/service-requests/{request_id}` | Admin/staff only. Set a status and optional `resolved_by`. |
| `DELETE` | `/api/v1/service-requests/{request_id}` | Authenticated. Only `pending` or `rejected` requests can be deleted; students can delete only their own. |

Create example:

```json
{
  "student_id": 1,
  "request_type": "Replacement ID card",
  "details": "My card is damaged."
}
```

Update example:

```json
{
  "status": "in_progress",
  "resolved_by": 4
}
```

Valid statuses are `pending`, `in_progress`, `completed`, and `rejected`. The update body requires `status`. If `resolved_by` is supplied, it must identify an admin or staff user. In the current implementation, omitting `resolved_by` also sets the stored value to `null`; it does not leave an earlier assignee unchanged.

## Student dashboard

| Method | Path | Access | Result |
|---|---|---|---|
| `GET` | `/api/v1/student/dashboard` | Authenticated user with a linked student profile | Profile, enrollments with course and department information, and service requests. |

If the current user has no linked student profile, the endpoint returns `404`. The response fields are `student`, `enrollments`, and `service_requests`. Each enrollment contains its own `id`, `status`, and nested `course`; each request includes `id`, `request_type`, `details`, `status`, and `created_at`.

## Document management and indexing

All document endpoints require `admin` or `staff`.

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/documents` | Upload and index one file; `201` if processing succeeds. |
| `GET` | `/api/v1/documents` | List documents, newest first. |
| `POST` | `/api/v1/documents/index` | Retry indexing documents currently `pending` or `failed`. |
| `POST` | `/api/v1/documents/{document_id}/reindex` | Clear and rebuild one document's chunks. |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete the database record, its chunks, and stored file; `204`. |

Upload uses a multipart field named `file`:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/documents" `
  -H "Authorization: Bearer <access-token>" `
  -F "file=@handbook.pdf"
```

Accepted extensions are `.pdf`, `.docx`, `.txt`, `.md`, and `.markdown`. The content type must also be in the server's accepted list. Uploads above `MAX_UPLOAD_SIZE_MB` return `413`; validation errors return `400`; a file that cannot be processed returns `422` and is marked `failed`.

The document response includes `id`, `title`, `filename`, `content_type`, `size_bytes`, `uploader_id`, `status`, `error_message`, and `meta_data`. The upload flow uses `processing` while it works, `indexed` on success, and `failed` when processing fails. The database model defaults a new document to `pending`, and retry indexing selects `pending` and `failed` rows. Search also accepts `processed` rows, although the current indexing function sets successful documents to `indexed`.

## Chat and saved history

All chat routes require authentication.

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/chat` | Ask a question. |
| `POST` | `/api/v1/chat/ask` | Alias for `/chat`. |
| `POST` | `/api/v1/chat/sessions` | Create an empty titled session; `201`. |
| `GET` | `/api/v1/chat/sessions` | List the current user's sessions, newest first. |
| `GET` | `/api/v1/chat/sessions/{session_id}` | Return messages for a session owned by the current user. |
| `DELETE` | `/api/v1/chat/sessions/{session_id}` | Delete an owned session and its messages; `204`. |
| `DELETE` | `/api/v1/chat/sessions/{session_id}/messages/{message_id}` | Delete one message belonging to an owned session; `204`. |

Chat request:

```json
{
  "message": "What documents are needed for admission?",
  "session_id": null
}
```

`session_id` is optional. When omitted, chat creates a session for the current database user. If it is supplied, the session must belong to that user. The response has `answer`, `sources`, `session_id`, and `message_id`. Each source has `document_id`, `filename`, `page_number` (possibly `null`), and `chunk_id`. The fixed no-answer response has an empty `sources` list. Empty messages return `400`; attempting to use another user's session returns `403`; provider failures from Groq return `502`.

Chat history returns an array of messages with `id`, `session_id`, `question`, `answer`, and parsed `source_references`. A user cannot read or delete another user's session.

## Admin user management

Every route below requires the `admin` role. There is no update route for users in the current API.

| Method | Path | Result |
|---|---|---|
| `POST` | `/api/v1/users` | Create a user; `201`. |
| `GET` | `/api/v1/users` | List users, ordered by email. |
| `GET` | `/api/v1/users/{user_id}` | Read a user; `404` if absent. |
| `DELETE` | `/api/v1/users/{user_id}` | Delete a non-admin user; `204`. Admin accounts cannot be deleted with this route (`400`). |

The create body has `email`, `full_name`, `password`, and `role`. Roles accepted by the schema are `admin`, `staff`, and `student`; the default role is `staff`. The password must have 8-128 characters. Duplicate email returns `409`.

## WebSocket chat

Connect using the token in the query string:

```text
ws://127.0.0.1:8000/ws/chat?token=<access-token>
```

Use `wss://` when the site uses HTTPS. A missing or invalid token closes the connection with policy code `1008`.

After connection, the server sends:

```json
{"event": "ready"}
```

Send a question:

```json
{"content": "When does registration begin?", "session_id": null}
```

The server sends a `processing` event and then one complete answer event:

```json
{
  "event": "answer",
  "answer": "Based on the college knowledge base:\n\n...",
  "sources": [],
  "session_id": 12,
  "message_id": 34
}
```

There is no token-by-token streamed answer. A question error is sent as `{"event":"error","detail":"..."}`. The WebSocket handler catches service errors and sends their message in this event.

## Common HTTP errors

| Status | Typical meaning |
|---|---|
| `400` | Invalid request value or disallowed state change. |
| `401` | Missing, invalid, expired, or inactive-user token; invalid login also returns `401`. |
| `403` | User role does not allow the operation, or an ownership check fails. |
| `404` | Requested record, course, department, profile, or session was not found. |
| `409` | Duplicate data or a record cannot be deleted while related data exists. |
| `413` | Upload is larger than the configured maximum. |
| `422` | Request validation failed, or document processing failed. |
| `502` | Configured Groq answer service failed. |

## Data validation details

The server validates request data with Pydantic before the endpoint's business checks. Validation errors normally use FastAPI's `422` response and include a `detail` array identifying the invalid fields. Business-rule failures use the statuses described in the endpoint sections above.

| Request model | Field rules currently enforced |
|---|---|
| `RegisterRequest` | Email uses `EmailStr`; name is 2-160 characters; password is 8-128 characters; roll number is 1-40 characters. |
| `DepartmentCreate` / `DepartmentUpdate` | Name is 2-120 characters; code is 2-20 characters. Both update fields are required. |
| `CourseCreate` / `CourseUpdate` | Code is 2-30 characters; title is 2-160; duration is 1-50; department ID is an integer; fees are optional, non-negative, and have at most 12 digits / 2 decimal places. Update requires code, title, duration, and department ID. |
| `StudentCreate` / `StudentUpdate` | Roll number is 1-40; name is 2-160; email is a plain string of 3-255 characters; semester, profile, and user ID are optional. Update requires the roll number, name, and email again. |
| `EnrollmentCreate` | Requires integer `student_id` and `course_id`. |
| `EnrollmentUpdate` | `status` must be exactly `pending`, `active`, `completed`, or `dropped`; the endpoint also checks the transition from the existing status. |
| `ServiceRequestCreate` | Requires integer `student_id` and `request_type` of 2-100 characters; details are optional text. |
| `ServiceRequestUpdate` | Requires status `pending`, `in_progress`, `completed`, or `rejected`; `resolved_by` is optional. |
| `ChatRequest` | Requires a string `message`; `session_id` is optional. Empty-after-trimming messages receive a business-rule `400`. |
| `ChatSessionCreate` | `title` defaults to `New conversation`; the schema does not set a maximum length. |
| `UserCreate` | Email uses `EmailStr`; name is 2-160; password is 8-128; role is one of `admin`, `staff`, `student` and defaults to `staff`. |

Some data rules exist in the endpoint or database rather than in the request schema. Examples include uniqueness checks, checking whether a foreign-key record exists, student ownership, and whether a delete is allowed while related records exist.

## Response shapes

### A chat answer

```json
{
  "answer": "Based on the college knowledge base:\n\nThe relevant passage...",
  "sources": [
    {
      "document_id": 8,
      "filename": "handbook.pdf",
      "page_number": 4,
      "chunk_id": 31
    }
  ],
  "session_id": 12,
  "message_id": 34
}
```

The exact answer depends on the selected provider. With no matches above the threshold, `sources` is an empty array and `answer` is the fixed no-answer text. `page_number` is `null` for text formats where the extractor does not provide pages. The authenticated request creates a session automatically when `session_id` is omitted.

### A student dashboard

The dashboard uses a nested shape rather than returning raw ORM rows:

```json
{
  "student": {
    "id": 3,
    "roll_number": "CS-2026-001",
    "name": "A Student",
    "email": "student@example.edu",
    "semester": 2,
    "profile": null
  },
  "enrollments": [
    {
      "id": 5,
      "status": "active",
      "course": {
        "id": 7,
        "code": "BIO101",
        "title": "Introduction to Biology",
        "duration": "One year",
        "details": null,
        "department_name": "Biology"
      }
    }
  ],
  "service_requests": []
}
```

`student`, `enrollments`, and `service_requests` are the top-level response keys. A course in this response includes `department_name`, while the standard `CourseRead` response exposes `department_id`.

### Chat history

`GET /api/v1/chat/sessions/{session_id}` returns an array. A message contains its numeric ID, session ID, original question, saved answer, and parsed source reference array. A session must exist and belong to the caller; otherwise the route returns `404`.

## Common end-to-end API workflows

### Register and authenticate a student

1. Send `POST /api/v1/auth/register` with the registration JSON from the authentication section.
2. Submit the same email/password as form fields to `POST /api/v1/auth/login`.
3. Use the resulting token with `GET /api/v1/auth/me` or another protected route.
4. The response's `student_id` is the student profile created during registration.

### Build a small academic record

An admin or staff token is required for these steps:

1. `POST /api/v1/departments` with `{"name":"Biology","code":"BIO"}`.
2. Use the returned department `id` in `POST /api/v1/courses`.
3. Create a student through registration (student self-registration) or `POST /api/v1/students` (admin/staff).
4. `POST /api/v1/enrollments` with the returned student and course IDs.
5. Optionally use `PATCH /api/v1/enrollments/{id}` to move from `pending` to `active`.

If an ID is wrong, the course endpoint returns `404` for an unknown department, and enrollment creation returns `404` if either referenced record is missing. Duplicate course codes and duplicate student-course pairs return `409`.

### Create and process a student's request

1. The student creates a request with their own `student_id`.
2. The student can list it through `GET /api/v1/service-requests`.
3. An admin/staff user changes the status with `PATCH /api/v1/service-requests/{id}`.
4. The student can view the updated status.

Students cannot set `in_progress`, `completed`, or `rejected` themselves; the update endpoint checks the caller role before changing the request.

## Browser and API interaction notes

- The browser sends the login form as `FormData`, which produces the fields required by `OAuth2PasswordRequestForm`.
- The shared browser API helper adds `Authorization: Bearer ...` when a token exists and sets JSON content type for JSON bodies.
- The client treats `204 No Content` as an empty result rather than trying to parse JSON.
- The browser uses REST chat in some UI actions and WebSocket chat for the realtime chat view. Both return completed answers, but only the WebSocket path sends event envelopes.
- Server-side access checks apply even if a browser menu hides a particular action. Hiding a UI element is not authorization.

For token and role behavior, see [Authentication and authorization](authentication.md). For exact indexing and retrieval behavior, see [Document processing and RAG chat](rag_system.md).
