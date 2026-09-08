# Viva Preparation

This document contains common viva/interview questions about the College AI Assistant project and their answers based on the architecture and implementation details.

### 1. What problem does this project solve, and who are its users?
This project solves the dual problem of managing structured college operations (like departments, courses, students, and enrollments) while providing a reliable student helpdesk system. It offers an AI assistant that answers queries based strictly on approved college documents, avoiding hallucinations. The users are **Admins** (system configuration and document upload), **Staff** (managing operations and requests), and **Students** (using the dashboard and AI helpdesk).

### 2. Why is FastAPI suitable for this backend?
FastAPI is highly performant, supports asynchronous programming, and provides automatic API documentation (Swagger UI). It integrates seamlessly with Pydantic for request/response validation, which is ideal for building robust, typed REST APIs and realtime WebSocket endpoints required for the chat feature.

### 3. Why are Pydantic schemas separated from SQLAlchemy models?
This separation of concerns ensures that database internals are isolated from API contracts. **SQLAlchemy models** define the database schema (tables, relationships, ORM persistence), while **Pydantic schemas** validate and serialize incoming HTTP requests and outgoing responses. This decoupling prevents accidental exposure of sensitive database fields (like password hashes) and allows the API shape to evolve independently of the database.

### 4. How does JWT authentication work in the project?
The project uses the OAuth2 Password Bearer flow. When a user authenticates at `/api/v1/auth/login`, the backend verifies their hashed password and issues a JSON Web Token (JWT). The client includes this token in the `Authorization` header for subsequent requests. The FastAPI backend uses a `get_current_user` dependency to intercept requests, decode the JWT using a secure secret key, and identify the authenticated user.

### 5. How is role-based access enforced?
Role-based access control (RBAC) is enforced through FastAPI dependency injection. Users have specific roles (e.g., Admin, Staff, Student) stored in the database. Protected endpoints use custom dependencies to verify the role in the decoded JWT. For example, department and document uploads require Admin/Staff permissions, whereas students are restricted to accessing their own service requests and the chat bot.

### 6. What are chunking, embeddings, and vector search?
These are the core steps of the RAG (Retrieval-Augmented Generation) pipeline:
- **Chunking**: Slicing the text extracted from uploaded documents (PDFs, DOCX, TXT) into smaller, manageable segments (e.g., sliding window chunks) while preserving page context.
- **Embeddings**: Passing these chunks through a semantic model (like `sentence-transformers`) to convert the text into numerical arrays (vectors) that capture meaning.
- **Vector Search**: When a question is asked, it is also embedded into a vector. The PostgreSQL database (using the **PGVector** extension) calculates the cosine distance between the query vector and chunk vectors to find the most semantically relevant text.

### 7. How does the RAG pipeline prevent unsupported answers?
The pipeline prevents hallucinations (guessing) by heavily grounding the generation phase. The prompt builder strictly instructs the LLM (like Groq) to *"Answer the question using the provided context from college documents. If the context does not contain enough information, say so."* Additionally, the project supports a default `retrieval_only` provider that bypasses external LLMs entirely, directly returning matching approved excerpts without generation.

### 8. Why are source references returned with the chatbot answer?
Returning source references ensures transparency and builds trust. The response payload includes metadata such as the `document_id`, `filename`, and `page_number` corresponding to the knowledge chunks the LLM used. This allows students and staff to verify the chatbot's answers against the original approved college documents.

### 9. How do Alembic migrations help the team?
Alembic provides version control for the PostgreSQL database schema. Instead of manually executing SQL scripts to create or alter tables (including adding PGVector types), Alembic allows the team to define incremental schema changes in Python. `alembic upgrade head` safely applies these changes across development, testing, and production environments, keeping the database in sync with SQLAlchemy models.

### 10. Which tests prove that the main workflow works correctly?
The primary validation is the **clean-database smoke test (integration test)**, which verifies the end-to-end flow: applying database migrations, authenticating users, processing document uploads (extraction, chunking, embedding), executing source-backed RAG chat, and loading the browser UI. Additionally, focused unit tests (using FastAPI's `TestClient` and mocking external LLM calls) validate upload integrity, chunking logic, vector normalization, and API endpoint correctness.
