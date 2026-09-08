from sqlalchemy.orm import Session

from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.services.chunking import chunk_pages
from app.services.embedding import embed
from app.services.vector_store import similarity_search


def index_document(db: Session, document: KnowledgeDocument, pages: list[tuple[int | None, str]]) -> None:
    try:
        indexed_chunks = 0
        for index, (page_number, text) in enumerate(chunk_pages(pages)):
            if text.strip():
                db.add(KnowledgeChunk(document_id=document.id, chunk_index=index, text=text, embedding=embed(text), page_number=page_number))
                indexed_chunks += 1
        if indexed_chunks == 0:
            raise ValueError("Document did not contain extractable text")
        document.status = "indexed"
        db.commit()
    except Exception:
        db.rollback()
        raise


def retrieve(db: Session, question: str, limit: int = 5):
    return similarity_search(db, question, limit)
