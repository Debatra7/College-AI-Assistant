from sqlalchemy import ForeignKey, String, UniqueConstraint, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from datetime import datetime

class Enrollment(Base):
	__tablename__ = "enrollments"
	__table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_student_course"),)

	id: Mapped[int] = mapped_column(primary_key=True)
	student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
	course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
	status: Mapped[str] = mapped_column(String(20), default="pending")
	enrolled_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
	meta_data: Mapped[str] = mapped_column(Text, nullable=True)
	student: Mapped["Student"] = relationship(back_populates="enrollments")
	course: Mapped["Course"] = relationship(back_populates="enrollments")
