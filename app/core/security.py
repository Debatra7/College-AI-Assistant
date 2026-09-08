"""Security utilities for College AI Assistant.

This module provides password hashing, JWT token creation/validation, and FastAPI dependencies for authentication and role-based access control.
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import bcrypt
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import User
from app.db.session import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
ADMIN_USER_ID = "admin"


def _bcrypt_secret(password: str) -> bytes:
	"""Convert password to bytes and truncate to 72 characters."""
	return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(_bcrypt_secret(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(_bcrypt_secret(password), hashed_password.encode("utf-8"))
    except (TypeError, ValueError):
        return False


def create_access_token(subject: str) -> str:
    """Create a JWT access token for the given subject.

    The token includes an expiration based on the configured minutes.
    """
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expires}, settings.secret_key, algorithm="HS256")


def user_from_token(token: str, db: Session) -> User:
    """Decode a JWT token and retrieve the corresponding User instance.

    Raises HTTPException on invalid credentials. Handles a special admin user.
    """
    credentials_error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials")
    try:
        subject = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"]).get("sub")
    except (JWTError, TypeError, ValueError) as exc:
        raise credentials_error from exc
    
    # Handle admin user from .env credentials
    if subject == ADMIN_USER_ID:
        from app.db.admin import ensure_admin
        return ensure_admin(db)

    user = db.get(User, int(subject)) if subject else None
    if not user or not user.is_active:
        raise credentials_error
    return user


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: Annotated[Session, Depends(get_db)]) -> User:
    """FastAPI dependency that returns the current authenticated user."""
    return user_from_token(token, db)


def require_roles(*roles: str):
    """Dependency factory that restricts access to users with specified roles."""
    def dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return dependency
