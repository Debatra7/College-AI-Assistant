from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Department
from app.db.session import get_db
from app.schemas import DepartmentCreate, DepartmentRead, DepartmentUpdate

router = APIRouter()


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
	if db.scalar(select(Department).where(Department.name == payload.name)):
		raise HTTPException(status_code=409, detail="Department name already exists")
	if db.scalar(select(Department).where(Department.code == payload.code)):
		raise HTTPException(status_code=409, detail="Department code already exists")
	department = Department(name=payload.name, code=payload.code)
	db.add(department)
	db.commit()
	db.refresh(department)
	return department


@router.get("", response_model=list[DepartmentRead])
def list_departments(db: Session = Depends(get_db)):
	return list(db.scalars(select(Department).order_by(Department.name)))


@router.get("/{department_id}", response_model=DepartmentRead)
def get_department(department_id: int, db: Session = Depends(get_db)):
	department = db.get(Department, department_id)
	if not department:
		raise HTTPException(status_code=404, detail="Department not found")
	return department


@router.patch("/{department_id}", response_model=DepartmentRead)
def update_department(department_id: int, payload: DepartmentUpdate, db: Session = Depends(get_db)):
	department = db.get(Department, department_id)
	if not department:
		raise HTTPException(status_code=404, detail="Department not found")
	if db.scalar(select(Department).where(Department.name == payload.name, Department.id != department_id)):
		raise HTTPException(status_code=409, detail="Department name already exists")
	if db.scalar(select(Department).where(Department.code == payload.code, Department.id != department_id)):
		raise HTTPException(status_code=409, detail="Department code already exists")
	department.name = payload.name
	department.code = payload.code
	db.commit()
	db.refresh(department)
	return department


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: int, db: Session = Depends(get_db)):
	department = db.get(Department, department_id)
	if not department:
		raise HTTPException(status_code=404, detail="Department not found")
	if department.courses:
		raise HTTPException(status_code=409, detail="Department still has courses")
	db.delete(department)
	db.commit()
