# Retrieval-Augmented Generation (RAG) System

The chatbot leverages a Retrieval-Augmented Generation (RAG) architecture to provide accurate, grounded answers based *only* on approved college documents, preventing hallucinations.

```text
Uploaded Document (.pdf / .docx / .txt / .md)
    │
    ▼
validate_upload() (app/services/document_loader.py)
    │
    ▼
extract_text() ──► [(page_number, text), ...]
    │
    ▼
chunk_pages() (app/services/chunking.py) ──► [(page_number, chunk_text), ...]
    │
    ▼
embed() (app/services/embedding.py) ──► 384-dimensional dense vector
    │
    ▼
index_document() (app/services/rag_service.py) ──► KnowledgeChunk (PostgreSQL PGVector)
```

If indexing fails after upload, the document row is marked `failed` with the processing error so staff can inspect it and retry with `/documents/{id}/reindex`.

---

## 1. Data Ingestion Pipeline

When an admin or staff member uploads a document via `POST /api/v1/documents`, the system executes the ingestion pipeline:

### 1.1 Validation & Text Extraction (`app/services/document_loader.py`)
- Supported file types: `.pdf`, `.docx`, `.txt`, `.md`, `.markdown`.
- Configurable maximum size (default: 10MB via `MAX_UPLOAD_SIZE_MB`).
- PDF text is extracted per page using `pypdf.PdfReader`:

```python
# app/services/document_loader.py
def extract_text(path: str) -> list[tuple[int | None, str]]:
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return [(index + 1, page.extract_text() or "") for index, page in enumerate(PdfReader(path).pages)]
    if suffix == ".docx":
        return [(None, "\n".join(paragraph.text for paragraph in DocxDocument(path).paragraphs))]
    return [(None, Path(path).read_text(encoding="utf-8"))]
```

### 1.2 Chunking (`app/services/chunking.py`)
Text is split into sliding windows preserving page numbering:
- **Chunk Size**: 900 words.
- **Overlap**: 120 words (prevents context cutoff across boundaries).

```python
# app/services/chunking.py
def chunk_pages(pages: list[tuple[int | None, str]], chunk_size: int = 900, overlap: int = 120) -> list[tuple[int | None, str]]:
    chunks: list[tuple[int | None, str]] = []
    for page_number, text in pages:
        words = text.split()
        start = 0
        while start < len(words):
            end = min(start + chunk_size, len(words))
            chunks.append((page_number, " ".join(words[start:end])))
            if end == len(words):
                break
            start = end - overlap
    return chunks
```

### 1.3 Embedding Generation (`app/services/embedding.py`)
- Model: `sentence-transformers/all-MiniLM-L6-v2` (configured via `EMBEDDING_MODEL` in [config.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/core/config.py)).
- Produces normalized 384-dimensional dense vectors.
- Cached as a singleton using `@lru_cache(maxsize=1)`.

```python
# app/services/embedding.py
@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    return SentenceTransformer(get_settings().embedding_model)

def embed(text: str) -> list[float]:
    vector = get_embedding_model().encode(text, normalize_embeddings=True, convert_to_numpy=True)
    return vector.tolist()
```

### 1.4 Vector Storage & Persistence (`app/services/rag_service.py`)
Chunks are inserted into PostgreSQL with the PGVector extension enabled:

```python
# app/services/rag_service.py
def index_document(db: Session, document: KnowledgeDocument, pages: list[tuple[int | None, str]]) -> None:
    try:
        for index, (page_number, text) in enumerate(chunk_pages(pages)):
            if text.strip():
                db.add(KnowledgeChunk(
                    document_id=document.id,
                    chunk_index=index,
                    text=text,
                    embedding=embed(text),
                    page_number=page_number
                ))
        document.status = "indexed"
        db.commit()
    except Exception:
        db.rollback()
        raise
```

---

## 2. Query & Retrieval Pipeline

When a user submits a question via `POST /api/v1/chat` or WebSocket `/ws/chat`:

```text
User Question: "What are the requirements for BCA?"
       │
       ▼
embed(question) ──► Query Vector (384 floats)
       │
       ▼
similarity_search() (app/services/vector_store.py)
  - PostgreSQL PGVector cosine_distance: KnowledgeChunk.embedding.cosine_distance(query_vector)
  - Filters by KnowledgeDocument.status in ('indexed', 'processed')
  - In-memory cosine dot-product fallback for SQLite/dev
       │
       ▼
Top K Results (Default k=5, min_score threshold)
       │
       ├── If no matches >= threshold: Return Fallback Message
       └── If matches found:
              │
              ▼
       build_grounded_prompt(question, contexts) (app/services/prompt_builder.py)
              │
              ▼
       LLM Provider (GroqProvider or RetrievalOnlyProvider)
              │
              ▼
       ChatResponse(answer=..., sources=[...])
```

### 2.1 Vector Similarity Search (`app/services/vector_store.py`)

Using PostgreSQL's `<=>` cosine distance operator:

```python
# app/services/vector_store.py
def similarity_search(db: Session, query: str, limit: int = 5) -> list[tuple[KnowledgeChunk, KnowledgeDocument, float]]:
    query_vector = embed(query)

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        distance = KnowledgeChunk.embedding.cosine_distance(query_vector).label("distance")
        rows = db.execute(
            select(KnowledgeChunk, KnowledgeDocument, distance)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(KnowledgeDocument.status.in_(["indexed", "processed"]))
            .order_by(distance)
            .limit(limit)
        ).all()
        # Similarity score = 1 - cosine_distance
        return [(chunk, document, 1 - float(dist)) for chunk, document, dist in rows]

    # In-memory dot-product fallback (e.g. SQLite testing)
    ...
```

### 2.2 Prompt Construction (`app/services/prompt_builder.py`)

Grounded prompt injects context and restricts hallucination:

```python
# app/services/prompt_builder.py
def build_grounded_prompt(question: str, contexts: list[str]) -> str:
    context = "\n\n".join(contexts)
    return (
        "You are a friendly and helpful college assistant. "
        "Answer the question using the provided context from college documents. "
        "If the context does not contain enough information, say so.\n"
        f"\n\nContext:\n{context}\n\nQuestion: {question}"
    )
```

### 2.3 LLM Providers & Factory (`app/llm/`)
- **`RetrievalOnlyProvider`**: Default mode without requiring external API keys. Synthesizes answers directly from approved excerpts.
- **`GroqProvider`**: Calls Groq's high-speed API (`llama3-8b-8192` or configured `GROQ_MODEL`) with the grounded prompt.

```python
# app/llm/factory.py
def get_provider():
    settings = get_settings()
    return GroqProvider() if settings.llm_provider.lower() == "groq" and settings.groq_api_key else RetrievalOnlyProvider()
```

---

## 3. End-to-End Chat Service (`app/services/chat_service.py`)

```python
# app/services/chat_service.py
def answer_question(db, question: str, user_id: int | None = None, session_id: int | None = None) -> dict:
    settings = get_settings()
    all_matches = retrieve(db, question, limit=settings.retrieval_top_k)
    matches = [item for item in all_matches if item[2] >= settings.retrieval_min_score]

    sources = [
        {
            "document_id": document.id,
            "filename": document.filename,
            "page_number": chunk.page_number,
            "chunk_id": chunk.id
        }
        for chunk, document, _ in matches
    ]

    if not matches:
        answer = NO_ANSWER
    else:
        contexts = [match[0].text for match in matches]
        answer = get_provider().answer(question, contexts)

    # Persists session and message history if user_id is provided
    if user_id is not None:
        ...
        db.add(ChatMessage(session_id=session.id, question=question, answer=answer, source_references=json.dumps(sources)))
        db.commit()

    return {"answer": answer, "sources": sources, "session_id": saved_session_id, "message_id": saved_message_id}
```

The REST and WebSocket chat paths both accept an optional `session_id`. When a message is persisted, the response includes `session_id` and `message_id` so the browser can keep the active conversation and delete controls in sync with the database.
