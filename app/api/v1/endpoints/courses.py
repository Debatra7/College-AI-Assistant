from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Course, Department
from app.db.session import get_db
from app.schemas import CourseCreate, CourseRead, CourseUpdate

router = APIRouter()


def _details_dict(payload: CourseCreate | CourseUpdate) -> dict | None:
	if payload.details is None:
		return None
	details = payload.details.model_dump(exclude_none=True)
	return details or None


def _course_payload(payload: CourseCreate | CourseUpdate) -> dict:
	data = payload.model_dump(exclude={"details"})
	data["details"] = _details_dict(payload)
	return data


@router.post("", response_model=CourseRead, status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
	if not db.get(Department, payload.department_id):
		raise HTTPException(status_code=404, detail="Department not found")
	if db.scalar(select(Course).where(Course.code == payload.code)):
		raise HTTPException(status_code=409, detail="Course code already exists")
	course = Course(**_course_payload(payload))
	db.add(course)
	db.commit()
	db.refresh(course)
	return course


@router.get("", response_model=list[CourseRead])
def list_courses(db: Session = Depends(get_db)):
	return list(db.scalars(select(Course).order_by(Course.code)))


@router.get("/{course_id}", response_model=CourseRead)
def get_course(course_id: int, db: Session = Depends(get_db)):
	course = db.get(Course, course_id)
	if not course:
		raise HTTPException(status_code=404, detail="Course not found")
	return course


@router.patch("/{course_id}", response_model=CourseRead)
def update_course(course_id: int, payload: CourseUpdate, db: Session = Depends(get_db)):
	course = db.get(Course, course_id)
	if not course:
		raise HTTPException(status_code=404, detail="Course not found")
	if not db.get(Department, payload.department_id):
		raise HTTPException(status_code=404, detail="Department not found")
	if db.scalar(select(Course).where(Course.code == payload.code, Course.id != course_id)):
		raise HTTPException(status_code=409, detail="Course code already exists")
	for field, value in _course_payload(payload).items():
		setattr(course, field, value)
	db.commit()
	db.refresh(course)
	return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int, db: Session = Depends(get_db)):
	course = db.get(Course, course_id)
	if not course:
		raise HTTPException(status_code=404, detail="Course not found")
	if course.enrollments:
		raise HTTPException(status_code=409, detail="Course still has enrollments")
	db.delete(course)
	db.commit()
