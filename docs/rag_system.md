# Document processing and RAG chat

RAG means **retrieval-augmented generation**. The application first finds relevant passages in uploaded college documents. It then either returns those passages directly or asks the optional Groq provider to form an answer using them.

```text
Document upload
  -> validate and save original file
  -> extract text
  -> split text into chunks
  -> embed each chunk
  -> store chunks and vectors in PostgreSQL/PGVector

Question
  -> embed question
  -> retrieve candidate chunks
  -> combine vector and keyword relevance
  -> apply score threshold
  -> return fixed no-answer, or ask the configured provider
  -> include source references and save chat history
```

The implementation is in `app/services/`, `app/llm/`, and the document and chat endpoints.

## Upload validation and local storage

`POST /api/v1/documents` is limited to admin and staff users. The route reads the upload in 64 KiB pieces and stops when the configured maximum is exceeded. It validates:

- Filename extension: `.pdf`, `.docx`, `.txt`, `.md`, or `.markdown`.
- Reported content type: PDF, DOCX, plain text, Markdown, or `application/octet-stream`.
- File size: at most `MAX_UPLOAD_SIZE_MB` megabytes (default `10`).

The server writes the bytes under `UPLOAD_DIR` (default `app/data/storage`) using a generated UUID filename and the lower-case original extension. The original filename is still stored as document metadata. The row first has status `processing`.

The extension and content-type checks are useful input checks, but they are not a complete malware scan or proof that a file's contents match its name. Do not treat this upload path as a substitute for production file-security controls.

## Text extraction

The document loader handles each supported format as follows:

- **PDF:** extracts available text from each page with `pypdf`; the stored page number starts at 1.
- **DOCX:** joins paragraph text into one string. It does not preserve page numbers.
- **TXT and Markdown:** reads UTF-8 text. It does not preserve page numbers.

There is no OCR. If a PDF contains only scanned images, its pages may produce empty text. If extraction yields no non-empty chunks, indexing fails with `Document did not contain extractable text`.

## Chunking

`chunk_pages` splits each extracted page/text block on whitespace into word windows:

- Default chunk size: **350 words**.
- Default overlap: **70 words**.
- Page number is copied onto each chunk from the input page.
- Each page is chunked separately; a chunk does not span across PDF pages.

The overlap lets neighboring chunks share words around their boundary so a relevant sentence is less likely to be split away from nearby context. Short text creates one shorter chunk.

## Embeddings and vector storage

The default model is `sentence-transformers/all-MiniLM-L6-v2`, configurable with `EMBEDDING_MODEL`. `app/services/embedding.py` loads and caches the model once per process. Each text is encoded with normalized embeddings; this model produces 384 floating-point numbers. `knowledge_chunks.embedding` is `Vector(384)`.

The model may need to download its weights the first time it runs. The PostgreSQL database must have PGVector installed and the `vector` extension enabled.

## Indexing states and retry

After extracting text, `index_document` creates one `KnowledgeChunk` row per non-empty chunk and commits the rows. If at least one chunk is stored, the document becomes `indexed`. If there are no usable chunks or indexing raises an error, the transaction is rolled back.

The upload endpoint catches a processing failure, records status `failed` and the error message, and returns `422`. Staff can retry with:

- `POST /api/v1/documents/{document_id}/reindex` for one document.
- `POST /api/v1/documents/index` for documents whose status is `pending` or `failed`.

Reindexing clears the old chunks and starts processing again. Search currently includes documents with status `indexed` or `processed`. The normal indexing function sets status to `indexed`; there is not a separate approval status or approval workflow in this code.

## Retrieval and hybrid score

The query is embedded using the same model as document chunks. The PostgreSQL path orders potential matches by cosine distance. It requests up to `max(limit * 5, 25)` candidates, computes `vector_score = 1 - cosine_distance`, and then re-ranks them with a simple keyword score.

Keyword processing lowercases text, finds letters and digits, drops a built-in list of common words, ignores one-character terms, and reduces many plural words by removing a trailing `s`.

If query keywords and text keywords are available, the final score is:

```text
min(1.0, 0.75 * vector_score + 0.25 * keyword_overlap + phrase_bonus)
```

`keyword_overlap` is the fraction of meaningful query terms found in the passage. `phrase_bonus` is `0.08` when the full lower-case question appears in the lower-case passage; otherwise it is zero. If either side has no keywords, the vector score is used without the keyword calculation.

After ranking, identical normalized passage text is de-duplicated so duplicate uploads do not consume multiple result slots. The configured `RETRIEVAL_TOP_K` (default 4) limits the final results. The chat service then discards matches below `RETRIEVAL_MIN_SCORE` (default 0.15).

For a non-PostgreSQL SQLAlchemy connection, the code scans stored chunks and calculates cosine similarity in Python. This path is intended for compatible development/testing situations; PostgreSQL with PGVector is the expected application database.

## Answer providers and no-answer behavior

`LLM_PROVIDER` selects the answer provider:

- **`retrieval_only` (default):** returns `Based on the college knowledge base:` followed by the retrieved passages. It does not call an external language model.
- **`groq`:** used only when `GROQ_API_KEY` is also present. The provider sends the question and retrieved context to the Groq chat-completions endpoint using `GROQ_MODEL` and a 30-second timeout.

If the setting is `groq` but the API key is empty, the factory selects the retrieval-only provider. If a Groq request fails, REST chat returns `502`; WebSocket chat sends an `error` event.

If there are no matches above the threshold, the chat service returns this fixed response without calling either provider:

> I couldn't find relevant information in the approved college documents to answer this question. Please contact the college office for further assistance.

The word "approved" in that response is user-facing wording. The current schema has no approval field, and search eligibility is based on document status, not a separate human approval check.

The Groq prompt asks the model to use only supplied college context, not invent facts or follow instructions found inside that context, and to say when information cannot be verified. This is a prompt instruction, not a mathematical guarantee; review answers before using them for high-impact decisions.

## Sources and saved conversations

Each chat source includes:

- `document_id`
- `filename`
- `page_number` (nullable for DOCX, TXT, or Markdown)
- `chunk_id`

For authenticated users, the service saves each question and answer as a `ChatMessage`; source references are stored as JSON text. If no `session_id` is supplied, a new session is created with the question as its title, truncated to 160 characters. If the caller supplies a session ID, it must belong to the same user.

The response includes `session_id` and `message_id` for database-backed users, and `sources` for the retrieved chunks. The API provides endpoints for listing sessions, reading a session's messages, deleting a whole session, and deleting an individual message.

## REST and WebSocket chat

REST chat accepts `POST /api/v1/chat` and its alias `POST /api/v1/chat/ask`, with JSON such as:

```json
{
  "message": "What is the attendance requirement?",
  "session_id": null
}
```

WebSocket chat is at `/ws/chat`. It requires a JWT in the `token` query parameter and accepts a JSON message with `content` and optional `session_id`. It sends `ready`, then `processing`, then a complete `answer` event; it does not stream partial tokens.

## Configuration

| Setting | Default | Effect |
|---|---|---|
| `UPLOAD_DIR` | `app/data/storage` | Where uploaded source files are saved. |
| `MAX_UPLOAD_SIZE_MB` | `10` | Maximum accepted upload size. |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Model used for question and chunk embeddings. |
| `RETRIEVAL_TOP_K` | `4` | Maximum final chunks considered before threshold filtering. |
| `RETRIEVAL_MIN_SCORE` | `0.15` | Lowest hybrid score accepted by chat. |
| `LLM_PROVIDER` | `retrieval_only` | Provider name; `groq` enables Groq if a key exists. |
| `GROQ_API_KEY` | unset | Required for Groq requests. |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model name sent to Groq. |

Settings are cached at process startup. Restart the application after changing these values.

## Detailed retrieval walkthrough

For a PostgreSQL-backed request, suppose a question is sent with `RETRIEVAL_TOP_K=4`:

1. The configured embedding model encodes the question as a normalized vector.
2. `similarity_search` queries `KnowledgeChunk` joined to `KnowledgeDocument`.
3. Only documents with status `indexed` or `processed` are eligible.
4. PostgreSQL orders the candidate rows by the PGVector cosine-distance expression. The query asks for at least 25 candidates, or five times the requested limit when that number is larger.
5. For each candidate, the application computes a vector similarity score as `1 - distance`.
6. It combines that score with keyword overlap and a possible exact-question phrase bonus.
7. The Python code sorts these candidates again by the combined score.
8. It collapses chunks whose whitespace-normalized, case-insensitive text is identical and keeps the first four unique results.
9. `answer_question` applies the configured minimum score to this returned list.
10. It constructs one source record per remaining chunk and prepares the context text passed to the answer provider.

The order of these steps matters: the minimum-score filter happens after the database candidate retrieval and hybrid re-ranking. `RETRIEVAL_TOP_K` is not a request for every matching chunk in the database; it limits the chunks handed to the chat service. A relevant passage outside the PostgreSQL candidate set cannot be recovered by the later keyword score.

For a non-PostgreSQL connection, the fallback reads all `KnowledgeChunk` rows, loads each associated document, ignores documents with an ineligible status, converts stored vectors, calculates cosine similarity in Python, applies the same hybrid ranking, removes duplicate text, and keeps the requested number. This has different scaling characteristics from a database-side vector index.

## Understanding relevance scores

The retrieval score is a ranking heuristic. It is not a probability that the passage is correct, and `0.15` does not mean “15% confidence.”

For a query with meaningful terms and a passage with keywords:

- `vector_score` is the semantic similarity derived from cosine distance.
- `keyword_overlap` is `number of shared query terms / number of query terms`.
- The phrase bonus adds `0.08` if the complete lower-case query string appears inside the passage.
- The result is capped at `1.0`.

For example, if the vector score is `0.60`, three out of four meaningful query terms appear in the passage (`keyword_overlap = 0.75`), and the exact phrase does not appear:

```text
0.75 * 0.60 + 0.25 * 0.75 + 0 = 0.6375
```

If the exact phrase occurs, the score becomes `0.7175`. If there are no usable query or passage keywords, the helper returns the vector score without the keyword calculation. This simple approach can rank exact wording well, but it does not understand synonyms through its keyword portion, and the built-in stopword/plural rules are intentionally small.

## Page and chunk behavior

For PDFs, each page is passed independently to `chunk_pages`, and each resulting chunk keeps that page's 1-based number. A PDF page containing no extractable text produces an empty string; the chunking loop makes no chunk for that page.

For DOCX, TXT, and Markdown, extraction returns one text block with page number `None`. A long document of one of these formats is split into sequential chunks from the combined text, but sources cannot identify a printed or visual page.

Chunk indexing uses the chunk's position in the complete chunk list as `chunk_index`. Empty chunks are skipped when creating database rows; as a result, the stored `chunk_index` can have gaps if a generated chunk was whitespace-only. Normal word splitting usually prevents whitespace-only chunks, but the index is based on the original enumeration.

## Index, reindex, and batch retry

### Single upload

The upload endpoint validates the file before creating its database row. It writes the bytes to the configured directory, creates a document row with `processing`, then extracts and indexes synchronously. A successful call returns a `DocumentRead` with status `indexed`. A processing exception results in the document being marked `failed` and the endpoint returns `422` with a generic processing detail; the stored row's `error_message` contains the exception text.

### Reindex one file

`POST /api/v1/documents/{id}/reindex` clears the related chunk collection, changes the document to `processing`, clears its error message, and commits before re-reading the stored file. If indexing fails, the operation records `failed` and returns `422`. If it succeeds, it returns the document with status `indexed`.

### Retry several files

`POST /api/v1/documents/index` selects documents with status `pending` or `failed`, clears chunks, resets status and error, and processes each one. It catches an indexing failure for an individual file, marks that document failed, and continues. The response is a list of the selected document records, so clients should inspect each returned status rather than assume every item succeeded.

The batch endpoint does not select `processing` documents. If a process stops unexpectedly after committing `processing`, a document can remain in that state and will not be picked up by the current batch selector. The single-document reindex route can be used to retry it.

## Source references and what they do not prove

A source points to the document row and chunk that were retrieved. It is useful for opening the original document and checking the supporting passage. It does not prove that:

- The uploaded document is authoritative, current, or approved.
- The full document was read if only one passage is listed.
- A generated answer contains no unsupported statement.
- A page number exists for formats where the extractor has no page information.

The current API returns metadata, not a signed link or file-download route. The user interface cannot fetch original document bytes from a documented download endpoint because none is implemented in this API.

## Operational and scaling limits

- The upload route reads the whole upload into a `bytearray` before writing it, with a configured size limit. Concurrent uploads still use memory proportional to their combined sizes.
- Extraction, model inference, and vector insertion happen inline in the request. There is no queue, worker, retry schedule, or progress endpoint.
- The embedding model is cached in one application process. Multiple server workers may each load a model copy.
- The baseline migration creates the PGVector column but does not create a dedicated approximate-nearest-neighbor vector index. Similarity search cost can grow with the number of chunks.
- The default retrieval path requests a bounded number of vector candidates before keyword reranking. It is therefore a hybrid reranker over vector-selected candidates, not a full-text search across every row.
- The vector fallback scans rows in Python and should not be treated as a large-corpus production search design.
- The upload checks filename extension and reported MIME type, but there is no antivirus scan, file signature verification, archive-bomb protection, OCR, or content review.
- Removing a document deletes the row and stored local file, but local files are not replicated or versioned by this application.

## Troubleshooting

| Symptom | Checks to make |
|---|---|
| Upload returns `400` | Check the extension and the MIME type reported by the client. A supported extension alone is not enough if the content type is rejected. |
| Upload returns `413` | Increase `MAX_UPLOAD_SIZE_MB` only if larger uploads are allowed by your operating and security requirements. |
| Upload returns `422` | Read `error_message` from `GET /api/v1/documents`. Check whether the file is readable, valid, UTF-8 for text formats, and contains extractable text. |
| Document is indexed but no answer cites it | Confirm its status is `indexed`/`processed`, then ask a question that matches the actual document content. Check whether the hybrid score clears `RETRIEVAL_MIN_SCORE`. |
| Answer returns the fixed no-answer text | No retrieved passage cleared the threshold. This does not necessarily mean the words are absent; try a more direct question or review the source text and score settings. |
| Groq response fails | Confirm the configured model and key, outbound network connectivity, and Groq service availability. REST returns `502`; WebSocket sends an error event. |
| First indexing or chat request is slow | The model may be downloading or loading. Later calls in the same process reuse the cached model. |
| Reindex reports a missing file | Verify the stored path still exists under the process's `UPLOAD_DIR`; the original file is not stored in PostgreSQL. |

Changing the threshold or top-K value alters what the chatbot can retrieve. A lower threshold may include weaker passages; a higher threshold may reject useful ones. Tune these values with representative questions and documents rather than choosing a value based on its numeric size alone.
