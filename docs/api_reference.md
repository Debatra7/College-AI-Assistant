# API Reference & Workflows

All REST endpoints are versioned under `/api/v1/` and defined using FastAPI routers in `app/api/v1/endpoints/`.

---

## 1. Authentication Endpoints (`/api/v1/auth`)

| Endpoint | Method | Role | Request Body | Description |
|---|---|---|---|---|
| `/auth/register` | `POST` | Public | `RegisterRequest` | Registers student user + profile |
| `/auth/login` | `POST` | Public | Form data (`username`, `password`) | Returns JWT token |
| `/auth/me` | `GET` | Authenticated | None | Returns current user profile |

```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: POST /auth/login (credentials)
    API-->>Client: access_token
    Client->>API: GET /auth/me (Bearer token)
    API-->>Client: user profile
```

### Example: Register Student
**Request**: `POST /api/v1/auth/register`
```json
{
  "email": "john.doe@college.edu",
  "full_name": "John Doe",
  "password": "SecurePassword123!",
  "roll_number": "CS2026-001"
}
```
**Response**: `201 Created`
```json
{
  "id": 4,
  "email": "john.doe@college.edu",
  "full_name": "John Doe",
  "role": "student",
  "student_id": 2
}
```

### Example: Login
**Request**: `POST /api/v1/auth/login` (`application/x-www-form-urlencoded`)
```http
POST /api/v1/auth/login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=john.doe@college.edu&password=SecurePassword123!
```
**Response**: `200 OK`
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

---

## 2. Knowledge Base & Documents (`/api/v1/documents`)

*Requires `admin` or `staff` role.*

| Endpoint | Method | Description |
|---|---|---|
| `/documents` | `POST` | Upload & index file (`multipart/form-data`) |
| `/documents` | `GET` | List all documents and indexing status |
| `/documents/{id}` | `DELETE` | Delete document and remove file from disk |
| `/documents/index` | `POST` | Batch index pending/failed documents |
| `/documents/{id}/reindex` | `POST` | Clear chunks and re-embed document |

### Example: Upload Document
**Request**: `POST /api/v1/documents`
```bash
curl -X POST "http://localhost:8000/api/v1/documents" \
  -H "Authorization: Bearer <token>" \
  -F "file=@academic_calendar_2026.pdf"
```

**Response**: `201 Created`
```json
{
  "id": 1,
  "title": "academic_calendar_2026.pdf",
  "filename": "academic_calendar_2026.pdf",
  "content_type": "application/pdf",
  "size_bytes": 104857,
  "uploader_id": 2,
  "status": "indexed",
  "error_message": null,
  "meta_data": null
}
```

---

## 3. Grounded Chat & Sessions (`/api/v1/chat`)

| Endpoint | Method | Role | Description |
|---|---|---|---|
| `/chat` or `/chat/ask` | `POST` | Authenticated | Submit query to grounded RAG pipeline |
| `/chat/sessions` | `POST` | Authenticated | Create a new named chat session |
| `/chat/sessions` | `GET` | Authenticated | List all chat sessions of current user |
| `/chat/sessions/{id}` | `GET` | Authenticated | Retrieve message history with citations |
| `/chat/sessions/{id}` | `DELETE` | Authenticated | Delete chat session and its messages |

### Example: Chat Request & Grounded Citations
**Request**: `POST /api/v1/chat`
```json
{
  "message": "When is the last date to drop a course without penalty?",
  "session_id": 3
}
```

**Response**: `200 OK`
```json
{
  "answer": "According to the Academic Calendar, the deadline to drop a course without academic penalty is October 15th.",
  "session_id": 3,
  "message_id": 18,
  "sources": [
    {
      "document_id": 1,
      "filename": "academic_calendar_2026.pdf",
      "page_number": 2,
      "chunk_id": 5
    }
  ]
}
```

### Real-Time WebSocket Chat: `/ws/chat`
Connect to `ws://localhost:8000/ws/chat?token=<jwt_token>`.

1. On connection, server sends:
   ```json
   {"event": "ready"}
   ```
2. Client sends query:
   ```json
   {"content": "Where is the library located?", "session_id": 3}
   ```
   `session_id` is optional. When omitted, the server creates a new saved session for regular database-backed users.
3. Server emits status:
   ```json
   {"event": "processing"}
   ```
4. Server emits response:
   ```json
   {
     "event": "answer",
     "answer": "The central library is located in Building B, 2nd floor.",
     "session_id": 3,
     "message_id": 19,
     "sources": [...]
   }
   ```

---

## 4. Academic Administration & Student Portal

### Departments & Courses
- `GET /api/v1/departments`, `POST /api/v1/departments` (admin/staff)
- `GET /api/v1/courses`, `POST /api/v1/courses` (admin/staff)
- Example Course with JSONB details:
```json
{
  "code": "CS201",
  "title": "Data Structures & Algorithms",
  "duration": "1 Semester",
  "department_id": 1,
  "details": {
    "credits": 4,
    "lab_hours": 2,
    "prerequisites": ["CS101"]
  }
}
```

### Student Self-Service Portal (`/api/v1/student/dashboard`)
Allows authenticated students to access their courses, academic standing, and track their service requests in a single round-trip:

**Request**: `GET /api/v1/student/dashboard`
**Response**: `200 OK`
```json
{
  "profile": {
    "id": 1,
    "roll_number": "CS2026-001",
    "name": "John Doe",
    "email": "john.doe@college.edu",
    "semester": 3
  },
  "courses": [
    {
      "course_id": 1,
      "code": "CS201",
      "title": "Data Structures & Algorithms",
      "status": "enrolled"
    }
  ],
  "service_requests": [
    {
      "id": 12,
      "request_type": "Bonafide Certificate",
      "status": "pending",
      "created_at": "2026-09-01T10:00:00Z"
    }
  ]
}
```
