from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    require_roles,
    user_from_token,
    verify_password,
)


def test_password_hashing_and_verification():
    password = "CollegeSecurePass123!"

    encoded = hash_password(password)

    assert encoded != password
    assert verify_password(password, encoded)
    assert not verify_password("incorrect-password", encoded)


def test_jwt_token_generation_includes_subject_and_expiry():
    settings = get_settings()

    token = create_access_token("student-42")
    claims = jwt.decode(token, settings.secret_key, algorithms=["HS256"])

    assert claims["sub"] == "student-42"
    assert claims["exp"] > datetime.now(timezone.utc).timestamp()


def test_expired_jwt_is_rejected_before_database_lookup():
    settings = get_settings()
    expired = jwt.encode(
        {
            "sub": "42",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp()),
        },
        settings.secret_key,
        algorithm="HS256",
    )

    with pytest.raises(HTTPException) as exc_info:
        user_from_token(expired, db=None)

    assert exc_info.value.status_code == 401


def test_role_guard_allows_an_authorized_role():
    user = SimpleNamespace(role="staff")

    result = require_roles("admin", "staff")(user)

    assert result is user


def test_role_guard_rejects_an_unauthorized_role():
    user = SimpleNamespace(role="student")

    with pytest.raises(HTTPException) as exc_info:
        require_roles("admin", "staff")(user)

    assert exc_info.value.status_code == 403
