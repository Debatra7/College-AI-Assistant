from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Course, Enrollment, Student
from app.db.session import get_db
from app.schemas import EnrollmentCreate, EnrollmentRead, EnrollmentUpdate

router = APIRouter()


@router.post("", response_model=EnrollmentRead, status_code=status.HTTP_201_CREATED)
def create_enrollment(payload: EnrollmentCreate, db: Session = Depends(get_db)):
	if not db.get(Student, payload.student_id) or not db.get(Course, payload.course_id):
		raise HTTPException(status_code=404, detail="Student or course not found")
	if db.scalar(select(Enrollment).where(Enrollment.student_id == payload.student_id, Enrollment.course_id == payload.course_id)):
		raise HTTPException(status_code=409, detail="Student is already enrolled in this course")
	enrollment = Enrollment(**payload.model_dump())
	db.add(enrollment)
	db.commit()
	db.refresh(enrollment)
	return enrollment


@router.get("", response_model=list[EnrollmentRead])
def list_enrollments(db: Session = Depends(get_db)):
	return list(db.scalars(select(Enrollment).order_by(Enrollment.id)))


@router.get("/{enrollment_id}", response_model=EnrollmentRead)
def get_enrollment(enrollment_id: int, db: Session = Depends(get_db)):
	enrollment = db.get(Enrollment, enrollment_id)
	if not enrollment:
		raise HTTPException(status_code=404, detail="Enrollment not found")
	return enrollment


@router.patch("/{enrollment_id}", response_model=EnrollmentRead)
def update_enrollment(enrollment_id: int, payload: EnrollmentUpdate, db: Session = Depends(get_db)):
	enrollment = db.get(Enrollment, enrollment_id)
	if not enrollment:
		raise HTTPException(status_code=404, detail="Enrollment not found")
	allowed_transitions = {"pending": {"active", "dropped"}, "active": {"completed", "dropped"}, "completed": set(), "dropped": set()}
	if payload.status not in allowed_transitions.get(enrollment.status, set()):
		raise HTTPException(status_code=400, detail=f"Cannot transition enrollment from {enrollment.status} to {payload.status}")
	enrollment.status = payload.status
	db.commit()
	db.refresh(enrollment)
	return enrollment


@router.delete("/{enrollment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_enrollment(enrollment_id: int, db: Session = Depends(get_db)):
	enrollment = db.get(Enrollment, enrollment_id)
	if not enrollment:
		raise HTTPException(status_code=404, detail="Enrollment not found")
	db.delete(enrollment)
	db.commit()
