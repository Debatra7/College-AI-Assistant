from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.db.base import Base


class KnowledgeChunk(Base):
	__tablename__ = "knowledge_chunks"

	id: Mapped[int] = mapped_column(primary_key=True)
	document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"))
	chunk_index: Mapped[int] = mapped_column(Integer)
	text: Mapped[str] = mapped_column(Text)
	embedding: Mapped[list[float]] = mapped_column(Vector(384))
	page_number: Mapped[int | None] = mapped_column(nullable=True)
	document: Mapped["KnowledgeDocument"] = relationship(back_populates="chunks")
