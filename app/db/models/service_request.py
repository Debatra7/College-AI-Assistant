from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ServiceRequest(Base):
	__tablename__ = "service_requests"

	id: Mapped[int] = mapped_column(primary_key=True)
	student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
	request_type: Mapped[str] = mapped_column(String(100))
	details: Mapped[str] = mapped_column(Text, nullable=True)
	status: Mapped[str] = mapped_column(String(20), default="pending")
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
	resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
	student: Mapped["Student"] = relationship(back_populates="service_requests")
