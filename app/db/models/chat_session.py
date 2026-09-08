from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ChatSession(Base):
	__tablename__ = "chat_sessions"

	id: Mapped[int] = mapped_column(primary_key=True)
	user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
	title: Mapped[str] = mapped_column(String(160), default="New conversation")
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	user: Mapped["User"] = relationship(back_populates="chat_sessions")
	messages: Mapped[list["ChatMessage"]] = relationship(back_populates="session", cascade="all, delete-orphan")
