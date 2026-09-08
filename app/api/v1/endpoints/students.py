from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Student, User
from app.db.session import get_db
from app.schemas import StudentCreate, StudentRead, StudentUpdate

router = APIRouter()


@router.post("", response_model=StudentRead, status_code=status.HTTP_201_CREATED)
def create_student(payload: StudentCreate, db: Session = Depends(get_db)):
	existing = db.scalar(select(Student).where((Student.roll_number == payload.roll_number) | (Student.email == payload.email)))
	if existing:
		raise HTTPException(status_code=409, detail="Student roll number or email already exists")
	if payload.user_id is not None and not db.get(User, payload.user_id):
		raise HTTPException(status_code=404, detail="User not found")
	student = Student(**payload.model_dump())
	db.add(student)
	db.commit()
	db.refresh(student)
	return student


@router.get("", response_model=list[StudentRead])
def list_students(db: Session = Depends(get_db)):
	return list(db.scalars(select(Student).order_by(Student.roll_number)))


@router.get("/{student_id}", response_model=StudentRead)
def get_student(student_id: int, db: Session = Depends(get_db)):
	student = db.get(Student, student_id)
	if not student:
		raise HTTPException(status_code=404, detail="Student not found")
	return student


@router.patch("/{student_id}", response_model=StudentRead)
def update_student(student_id: int, payload: StudentUpdate, db: Session = Depends(get_db)):
	student = db.get(Student, student_id)
	if not student:
		raise HTTPException(status_code=404, detail="Student not found")
	if db.scalar(select(Student).where((Student.roll_number == payload.roll_number) | (Student.email == payload.email), Student.id != student_id)):
		raise HTTPException(status_code=409, detail="Student roll number or email already exists")
	if payload.user_id is not None:
		user = db.get(User, payload.user_id)
		linked = db.scalar(select(Student).where(Student.user_id == payload.user_id, Student.id != student_id))
		if not user or linked:
			raise HTTPException(status_code=409 if linked else 404, detail="User is already linked or not found")
	for field, value in payload.model_dump().items():
		setattr(student, field, value)
	db.commit()
	db.refresh(student)
	return student


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(student_id: int, db: Session = Depends(get_db)):
	student = db.get(Student, student_id)
	if not student:
		raise HTTPException(status_code=404, detail="Student not found")
	if student.enrollments or student.service_requests:
		raise HTTPException(status_code=409, detail="Student has related records")
	db.delete(student)
	db.commit()
