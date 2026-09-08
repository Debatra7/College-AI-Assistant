from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ChatMessage(Base):
	__tablename__ = "chat_messages"

	id: Mapped[int] = mapped_column(primary_key=True)
	session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
	question: Mapped[str] = mapped_column(Text)
	answer: Mapped[str] = mapped_column(Text)
	source_references: Mapped[str] = mapped_column(Text, default="[]")
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	session: Mapped["ChatSession"] = relationship(back_populates="messages")
