from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Student(Base):
	__tablename__ = "students"

	id: Mapped[int] = mapped_column(primary_key=True)
	roll_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
	name: Mapped[str] = mapped_column(String(160))
	email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
	semester: Mapped[int] = mapped_column(Integer, nullable=True)
	profile: Mapped[str] = mapped_column(Text, nullable=True)
	user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
	user: Mapped["User | None"] = relationship(back_populates="student")
	enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="student")
	service_requests: Mapped[list["ServiceRequest"]] = relationship(back_populates="student")
