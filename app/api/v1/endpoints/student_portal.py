from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_user
from app.db.models import Course, Department, Enrollment, ServiceRequest, Student, User
from app.db.session import get_db
from app.schemas import StudentDashboard

router = APIRouter()


@router.get("/student/dashboard", response_model=StudentDashboard)
def student_dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if not student:
        raise HTTPException(status_code=404, detail="No student profile linked to this account")

    enrollments = list(db.scalars(
        select(Enrollment)
        .where(Enrollment.student_id == student.id)
        .options(selectinload(Enrollment.course))
        .order_by(Enrollment.id)
    ))

    enrollment_data = []
    for enrollment in enrollments:
        course = enrollment.course
        department = db.get(Department, course.department_id)
        enrollment_data.append({
            "id": enrollment.id,
            "status": enrollment.status,
            "course": {
                "id": course.id,
                "code": course.code,
                "title": course.title,
                "duration": course.duration,
                "details": course.details,
                "department_name": department.name if department else None,
            },
        })

    requests = list(db.scalars(
        select(ServiceRequest)
        .where(ServiceRequest.student_id == student.id)
        .order_by(ServiceRequest.created_at.desc())
    ))

    return StudentDashboard(
        student={
            "id": student.id,
            "roll_number": student.roll_number,
            "name": student.name,
            "email": student.email,
            "semester": student.semester,
            "profile": student.profile,
        },
        enrollments=enrollment_data,
        service_requests=[
            {
                "id": request.id,
                "request_type": request.request_type,
                "details": request.details,
                "status": request.status,
                "created_at": request.created_at,
            }
            for request in requests
        ],
    )
