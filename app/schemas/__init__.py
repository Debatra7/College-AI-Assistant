from app.schemas.academic import (
    CourseCreate, CourseRead, CourseUpdate, DepartmentCreate, DepartmentRead, DepartmentUpdate,
    EnrollmentCreate, EnrollmentRead, EnrollmentUpdate, StudentCreate, StudentRead, StudentUpdate,
)
from app.schemas.service_request import ServiceRequestCreate, ServiceRequestRead, ServiceRequestUpdate
from app.schemas.auth import RegisterRequest, TokenResponse, UserCreate, UserRead
from app.schemas.documents import (
    ChatMessageRead, ChatRequest, ChatResponse, ChatSessionCreate, ChatSessionRead,
    DocumentRead, SourceRead,
)
from app.schemas.student_portal import StudentDashboard, StudentPortalCourse, StudentPortalEnrollment, StudentPortalProfile, StudentPortalServiceRequest

__all__ = [
    "CourseCreate", "CourseRead", "CourseUpdate", "DepartmentCreate", "DepartmentRead", "DepartmentUpdate",
    "EnrollmentCreate", "EnrollmentRead", "EnrollmentUpdate", "StudentCreate", "StudentRead", "StudentUpdate",
    "ServiceRequestCreate", "ServiceRequestRead", "ServiceRequestUpdate",
    "RegisterRequest", "TokenResponse", "UserCreate", "UserRead",
    "ChatMessageRead", "ChatRequest", "ChatResponse", "ChatSessionCreate", "ChatSessionRead",
    "DocumentRead", "SourceRead",
    "StudentDashboard", "StudentPortalCourse", "StudentPortalEnrollment", "StudentPortalProfile",
    "StudentPortalServiceRequest",
]
