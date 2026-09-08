from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ServiceRequest, Student, User
from app.db.session import get_db
from app.core.security import get_current_user
from app.schemas import ServiceRequestCreate, ServiceRequestRead, ServiceRequestUpdate

router = APIRouter()


@router.post("", response_model=ServiceRequestRead, status_code=status.HTTP_201_CREATED)
def create_service_request(payload: ServiceRequestCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	student = db.get(Student, payload.student_id)
	if not student:
		raise HTTPException(status_code=404, detail="Student not found")
	if user.role == "student" and student.user_id != user.id:
		raise HTTPException(status_code=403, detail="Students may only create their own requests")
	request = ServiceRequest(**payload.model_dump())
	db.add(request)
	db.commit()
	db.refresh(request)
	return request


@router.get("", response_model=list[ServiceRequestRead])
def list_service_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	query = select(ServiceRequest).order_by(ServiceRequest.created_at.desc())
	if user.role == "student":
		student = db.scalar(select(Student).where(Student.user_id == user.id))
		return list(db.scalars(query.where(ServiceRequest.student_id == student.id))) if student else []
	return list(db.scalars(query))


@router.get("/{request_id}", response_model=ServiceRequestRead)
def get_service_request(request_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	request = db.get(ServiceRequest, request_id)
	if not request:
		raise HTTPException(status_code=404, detail="Service request not found")
	student = db.scalar(select(Student).where(Student.user_id == user.id))
	if user.role == "student" and (not student or request.student_id != student.id):
		raise HTTPException(status_code=403, detail="Students may only view their own requests")
	return request


@router.patch("/{request_id}", response_model=ServiceRequestRead)
def update_service_request(request_id: int, payload: ServiceRequestUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.role not in {"admin", "staff"}:
		raise HTTPException(status_code=403, detail="Only staff can update service requests")
	request = db.get(ServiceRequest, request_id)
	if not request:
		raise HTTPException(status_code=404, detail="Service request not found")
	if payload.resolved_by is not None:
		assignee = db.get(User, payload.resolved_by)
		if not assignee or assignee.role not in {"admin", "staff"}:
			raise HTTPException(status_code=400, detail="Request must be resolved by staff or admin")
	allowed_statuses = {"pending", "in_progress", "completed", "rejected"}
	if payload.status and payload.status not in allowed_statuses:
		raise HTTPException(status_code=400, detail=f"Invalid status: {payload.status}")
	request.status = payload.status
	request.resolved_by = payload.resolved_by
	db.commit()
	db.refresh(request)
	return request


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service_request(request_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	request = db.get(ServiceRequest, request_id)
	if not request:
		raise HTTPException(status_code=404, detail="Service request not found")
	if request.status not in {"pending", "rejected"}:
		raise HTTPException(status_code=400, detail="Only pending or rejected requests can be deleted")
	student = db.scalar(select(Student).where(Student.user_id == user.id))
	if user.role == "student" and (not student or request.student_id != student.id):
		raise HTTPException(status_code=403, detail="Students may only delete their own requests")
	db.delete(request)
	db.commit()
