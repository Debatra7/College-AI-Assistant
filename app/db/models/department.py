from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Department(Base):
	__tablename__ = "departments"

	id: Mapped[int] = mapped_column(primary_key=True)
	name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
	code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
	courses: Mapped[list["Course"]] = relationship(back_populates="department")
