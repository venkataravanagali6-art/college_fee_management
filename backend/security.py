"""Authentication, password hashing, JWT tokens, and role-based access control."""

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from database import get_db
from models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# Ephemeral fallback only used if JWT_SECRET_KEY is not configured in .env
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)


def get_jwt_settings() -> Dict[str, Any]:
    """Read JWT settings from environment variables without hardcoding secrets."""
    secret_key = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret_key or secret_key == "replace_with_a_long_random_secret_key":
        secret_key = _EPHEMERAL_DEV_SECRET

    algorithm = os.getenv("JWT_ALGORITHM", "HS256")
    expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    return {
        "secret_key": secret_key,
        "algorithm": algorithm,
        "expire_minutes": expire_minutes,
    }


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    password_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:72],
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def create_access_token(
    data: Dict[str, Any], expires_delta: Optional[timedelta] = None
) -> str:
    """Create a signed JWT access token."""
    cfg = get_jwt_settings()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=cfg["expire_minutes"])
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, cfg["secret_key"], algorithm=cfg["algorithm"])


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT token and return the authenticated active User."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    cfg = get_jwt_settings()
    try:
        payload = jwt.decode(
            token, cfg["secret_key"], algorithms=[cfg["algorithm"]]
        )
        user_id_raw = payload.get("sub")
        if user_id_raw is None:
            raise credentials_exception
        user_id = int(user_id_raw)
    except (JWTError, ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise credentials_exception
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """FastAPI dependency factory enforcing that current_user has an allowed role."""

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return role_checker


def verify_college_access(current_user: User, college_id: int) -> None:
    """Enforce multi-college isolation for college_admin and student accounts."""
    if current_user.role == "super_admin":
        return
    if current_user.college_id != college_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you cannot access another college's data.",
        )
