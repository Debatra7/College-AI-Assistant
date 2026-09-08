from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class KnowledgeDocument(Base):
	__tablename__ = "knowledge_documents"

	id: Mapped[int] = mapped_column(primary_key=True)
	title: Mapped[str] = mapped_column(String(255))
	filename: Mapped[str] = mapped_column(String(255))
	content_type: Mapped[str] = mapped_column(String(120))
	storage_path: Mapped[str] = mapped_column(String(500))
	size_bytes: Mapped[int] = mapped_column()
	uploader_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
	status: Mapped[str] = mapped_column(String(30), default="pending")
	error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
	meta_data: Mapped[str] = mapped_column(Text, nullable=True)
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")
