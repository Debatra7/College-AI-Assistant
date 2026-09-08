from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.db.models import Student

from app.core.config import get_settings
from app.core.security import ADMIN_USER_ID, create_access_token, get_current_user, hash_password, verify_password
from app.db.models import User
from app.db.session import get_db
from app.schemas import RegisterRequest, TokenResponse, UserRead

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
	if db.scalar(select(User).where(User.email == payload.email)):
		raise HTTPException(status_code=409, detail="Email already registered")
	if db.scalar(select(Student).where(Student.roll_number == payload.roll_number)):
		raise HTTPException(status_code=409, detail="Roll number already registered")
	if db.scalar(select(Student).where(Student.email == payload.email)):
		raise HTTPException(status_code=409, detail="Email already associated with a student")
	user = User(email=payload.email, full_name=payload.full_name, hashed_password=hash_password(payload.password), role="student")
	db.add(user)
	db.flush()
	student = Student(roll_number=payload.roll_number, name=payload.full_name, email=payload.email, user_id=user.id)
	db.add(student)
	db.commit()
	db.refresh(user)
	# Get student_id directly from the student object
	student_id = student.id if student else None
	return UserRead(id=user.id, email=user.email, full_name=user.full_name, role=user.role, is_active=user.is_active, student_id=student_id)


@router.post("/login", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Session = Depends(get_db)):
	settings = get_settings()
	
	# Check if credentials match admin credentials from .env
	if form.username == settings.admin_email and form.password == settings.admin_password:
		return TokenResponse(access_token=create_access_token(ADMIN_USER_ID))
	
	# Normal user authentication from database
	user = db.scalar(select(User).where(User.email == form.username))
	if not user or not verify_password(form.password, user.hashed_password):
		raise HTTPException(status_code=401, detail="Incorrect email or password")
	return TokenResponse(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
	student_id = None
	if hasattr(user, 'student') and user.student:
		student_id = user.student.id
	return UserRead(id=user.id, email=user.email, full_name=user.full_name, role=user.role, is_active=user.is_active, student_id=student_id)
