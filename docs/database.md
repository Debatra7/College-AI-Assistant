# Database & Models Architecture

The application uses **PostgreSQL** with the **PGVector** extension (`vector(384)`) for relational entities and vector similarity retrieval, with Alembic managing schema migrations.

---

## 1. Schema Diagram & Relationships

```text
┌─────────────────┐           ┌─────────────────┐           ┌─────────────────┐
│   Department    │◄──────────┤     Course      │◄──────────┤   Enrollment    │
│  (id, name, ..) │  1     N  │(id, code, JSONB)│  1     N  │ (status, date)  │
└─────────────────┘           └─────────────────┘           └────────┬────────┘
                                                                     │ N
                                                                     │
┌─────────────────┐           ┌─────────────────┐                    │ 1
│      User       │◄──────────┤     Student     │◄───────────────────┘
│(id, email, role)│  1     1  │(roll_no, sem..) │
└────────┬────────┘           └────────┬────────┘
         │ 1                           │ 1
         │ N                           │ N
┌────────▼────────┐           ┌────────▼────────┐
│   ChatSession   │           │ ServiceRequest  │
│(id, title, date)│           │ (status, type)  │
└────────┬────────┘           └─────────────────┘
         │ 1
         │ N
┌────────▼────────┐
│   ChatMessage   │
│(Q, A, sources..)│
└─────────────────┘

┌────────────────────────┐         ┌────────────────────────┐
│   KnowledgeDocument    │◄────────┤     KnowledgeChunk     │
│(filename, path, status)│  1   N  │(embedding: Vector(384))│
└────────────────────────┘         └────────────────────────┘
```

---

## 2. Core SQLAlchemy 2.0 Model Implementations

All models inherit from `app.db.base.Base` and use modern SQLAlchemy 2.0 type annotations (`Mapped`, `mapped_column`).

### 2.1 User & Student Profiles (`app/db/models/user.py`, `student.py`)

A 1-to-1 relationship links a login `User` to a student record `Student`:

```python
# app/db/models/user.py
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(20), default="student")  # admin, staff, student
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    student: Mapped["Student | None"] = relationship(back_populates="user", uselist=False)
```

```python
# app/db/models/student.py
class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    roll_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    semester: Mapped[int] = mapped_column(Integer, nullable=True)
    profile: Mapped[str] = mapped_column(Text, nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    user: Mapped["User | None"] = relationship(back_populates="student")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="student")
    service_requests: Mapped[list["ServiceRequest"]] = relationship(back_populates="student")
```

### 2.2 Academic Hierarchy & JSONB Fields (`app/db/models/course.py`)

Courses contain flexible JSON attributes (`details`) stored natively in PostgreSQL `JSONB`:

```python
# app/db/models/course.py
class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(160))
    duration: Mapped[str] = mapped_column(String(50))
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # e.g. {"credits": 4, "prerequisites": ["CS101"]}
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    department: Mapped["Department"] = relationship(back_populates="courses")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="course")
```

### 2.3 Vector Storage with PGVector (`app/db/models/knowledge_chunk.py`)

Dense semantic vectors are indexed and stored via `pgvector.sqlalchemy.Vector`:

```python
# app/db/models/knowledge_chunk.py
from pgvector.sqlalchemy import Vector

class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(384))  # all-MiniLM-L6-v2 produces 384 dims
    page_number: Mapped[int | None] = mapped_column(nullable=True)
    document: Mapped["KnowledgeDocument"] = relationship(back_populates="chunks")
```

### 2.4 Chat History (`app/db/models/chat_session.py`, `chat_message.py`)

Sessions track individual user discussions, storing source citations as JSON:

```python
# app/db/models/chat_message.py
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    source_references: Mapped[str] = mapped_column(Text, default="[]")  # JSON serialized source metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
```

---

## 3. Database Session Lifecycle

Database sessions are managed cleanly per request in `app/db/session.py` using FastAPI's dependency generator:

```python
# app/db/session.py
engine = create_engine(database_url, pool_pre_ping=True)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

`pool_pre_ping=True` validates pooled connections before checkout, which helps long-running RAG requests recover cleanly if PostgreSQL has closed an idle connection.

---

## 4. Alembic Migrations

Migrations are stored in `alembic/versions/`. Whenever model definitions are updated, apply changes using:

```powershell
# Generate migration script
alembic revision --autogenerate -m "describe changes"

# Upgrade database to latest revision
alembic upgrade head

# Rollback one migration
alembic downgrade -1
```
