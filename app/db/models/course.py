from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Course(Base):
	__tablename__ = "courses"

	id: Mapped[int] = mapped_column(primary_key=True)
	code: Mapped[str] = mapped_column(String(30), unique=True, index=True)
	title: Mapped[str] = mapped_column(String(160))
	duration: Mapped[str] = mapped_column(String(50))
	details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
	fees: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
	department: Mapped["Department"] = relationship(back_populates="courses")
	enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="course")
