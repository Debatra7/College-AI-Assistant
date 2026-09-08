from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
	__tablename__ = "users"

	id: Mapped[int] = mapped_column(primary_key=True)
	email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
	full_name: Mapped[str] = mapped_column(String(160))
	hashed_password: Mapped[str] = mapped_column(String(255))
	role: Mapped[str] = mapped_column(String(20), default="student")
	is_active: Mapped[bool] = mapped_column(default=True)
	student: Mapped["Student | None"] = relationship(back_populates="user", uselist=False)
	chat_sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
