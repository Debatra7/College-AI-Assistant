from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StudentPortalCourse(BaseModel):
    id: int
    code: str
    title: str
    duration: str
    details: dict | None = None
    department_name: str | None = None


class StudentPortalEnrollment(BaseModel):
    id: int
    status: str
    course: StudentPortalCourse


class StudentPortalServiceRequest(BaseModel):
    id: int
    request_type: str
    details: str | None
    status: str
    created_at: object | None = None


class StudentPortalProfile(BaseModel):
    id: int
    roll_number: str
    name: str
    email: str
    semester: int | None
    profile: str | None


class StudentDashboard(BaseModel):
    student: StudentPortalProfile
    enrollments: list[StudentPortalEnrollment]
    service_requests: list[StudentPortalServiceRequest]
