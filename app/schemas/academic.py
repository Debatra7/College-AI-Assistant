from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=20)


class DepartmentUpdate(DepartmentCreate):
    pass


class DepartmentRead(ORMModel):
    id: int
    name: str
    code: str


class CourseDetails(BaseModel):
    model_config = ConfigDict(extra="allow")

    eligibility: str | None = None
    seats: int | None = Field(default=None, gt=0)
    mode: str | None = Field(default=None, max_length=30)
    objective: str | None = None
    syllabus: str | None = None
    career_paths: list[str] | None = None


class CourseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    title: str = Field(min_length=2, max_length=160)
    duration: str = Field(min_length=1, max_length=50)
    details: CourseDetails | None = None
    fees: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    department_id: int


class CourseUpdate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    title: str = Field(min_length=2, max_length=160)
    duration: str = Field(min_length=1, max_length=50)
    details: CourseDetails | None = None
    fees: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    department_id: int


class CourseRead(ORMModel):
    id: int
    code: str
    title: str
    duration: str
    details: dict | None
    fees: Decimal | None
    department_id: int


class StudentCreate(BaseModel):
    roll_number: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=255)
    semester: int | None = None
    profile: str | None = None
    user_id: int | None = None


class StudentUpdate(BaseModel):
    roll_number: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=255)
    semester: int | None = None
    profile: str | None = None
    user_id: int | None = None


class StudentRead(ORMModel):
    id: int
    roll_number: str
    name: str
    email: str
    semester: int | None
    profile: str | None


class EnrollmentCreate(BaseModel):
    student_id: int
    course_id: int


class EnrollmentUpdate(BaseModel):
    status: str = Field(pattern="^(pending|active|completed|dropped)$")


class EnrollmentRead(ORMModel):
    id: int
    student_id: int
    course_id: int
    status: str