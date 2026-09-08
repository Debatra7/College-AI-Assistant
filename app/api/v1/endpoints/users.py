from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas import UserCreate, UserRead

router = APIRouter(dependencies=[Depends(require_roles("admin"))])


@router.get("", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)):
	return list(db.scalars(select(User).order_by(User.email)))


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
	user = db.get(User, user_id)
	if not user:
		raise HTTPException(status_code=404, detail="User not found")
	return user


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
	if db.scalar(select(User).where(User.email == payload.email)):
		raise HTTPException(status_code=409, detail="Email already registered")
	user = User(
		email=payload.email,
		full_name=payload.full_name,
		hashed_password=hash_password(payload.password),
		role=payload.role,
		is_active=True,
	)
	db.add(user)
	db.commit()
	db.refresh(user)
	return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db)):
	user = db.get(User, user_id)
	if not user:
		raise HTTPException(status_code=404, detail="User not found")
	if user.role == "admin":
		raise HTTPException(status_code=400, detail="Cannot delete admin user")
	db.delete(user)
	db.commit()
