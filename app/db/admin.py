from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import User


def ensure_admin(db: Session) -> User:
	"""Create the admin user in the database from environment credentials if it does not exist."""
	settings = get_settings()
	admin = db.scalar(select(User).where(User.email == settings.admin_email))
	if admin is None:
		admin = User(
			email=settings.admin_email,
			full_name="Administrator",
			hashed_password=hash_password(settings.admin_password),
			role="admin",
			is_active=True,
		)
		db.add(admin)
		db.commit()
		db.refresh(admin)
	return admin
