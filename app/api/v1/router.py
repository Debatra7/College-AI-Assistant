from fastapi import APIRouter, Depends

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints import chat, courses, departments, documents, enrollments, service_requests, students, users
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.student_portal import router as student_portal_router
from app.core.security import require_roles


api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(student_portal_router, tags=["student-portal"])
admin_staff = [Depends(require_roles("admin", "staff"))]
api_router.include_router(departments.router, prefix="/departments", tags=["departments"], dependencies=admin_staff)
api_router.include_router(courses.router, prefix="/courses", tags=["courses"], dependencies=admin_staff)
api_router.include_router(students.router, prefix="/students", tags=["students"], dependencies=admin_staff)
api_router.include_router(enrollments.router, prefix="/enrollments", tags=["enrollments"], dependencies=admin_staff)
api_router.include_router(service_requests.router, prefix="/service-requests", tags=["service-requests"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
