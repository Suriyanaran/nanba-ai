"""
auth.py
-------
Authentication, JWT token lifecycle, role-based access control,
and rate limiting for Nanba AI.
"""

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Callable
from collections import defaultdict

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from dotenv import load_dotenv
from database import get_db
import models

load_dotenv()

# Environment configuration
JWT_SECRET = os.environ.get("JWT_SECRET", "nanba-ai-dev-secret-change-me")
JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", 60 * 24 * 7))  # 7 days

bearer_scheme = HTTPBearer(auto_error=False)


# --- Phone Masking ---

def mask_phone(phone: Optional[str]) -> str:
    """Mask phone number for safe privacy display: e.g. 9876543210 -> ******3210"""
    if not phone or len(phone) < 4:
        return "****"
    return "*" * (len(phone) - 4) + phone[-4:]


# --- Token Management ---

def create_access_token(user_id: int, role: str = "student") -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """
    Validates Bearer JWT and returns the active User.
    Enforces that user_id is never taken from client request body.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid, missing or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not credentials or not credentials.credentials:
        print("[AUTH DEBUG 401] Missing Authorization header or Bearer credentials")
        raise credentials_exception

    raw_token = credentials.credentials
    token_preview = f"{raw_token[:6]}...{raw_token[-4:]}" if len(raw_token) > 10 else "***"

    try:
        payload = jwt.decode(
            raw_token, JWT_SECRET, algorithms=[JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if user_id is None:
            print(f"[AUTH DEBUG 401] Token payload missing 'sub' claim (token preview: {token_preview})")
            raise credentials_exception
    except jwt.ExpiredSignatureError:
        print(f"[AUTH DEBUG 401] Token expired (token preview: {token_preview})")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as e:
        print(f"[AUTH DEBUG 401] JWT verification failed: {type(e).__name__} (token preview: {token_preview})")
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == int(user_id)).first()
    if user is None:
        print(f"[AUTH DEBUG 401] User ID {user_id} not found in database")
        raise credentials_exception
    return user



def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[models.User]:
    """Allows demo or fallback access for unauthenticated exploration while preferring JWT."""
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = jwt.decode(
            credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if user_id:
            return db.query(models.User).filter(models.User.id == int(user_id)).first()
    except Exception:
        pass
    return None


def require_role(allowed_roles: List[str]) -> Callable:
    """Dependency factory for Role-Based Access Control (RBAC)."""
    def role_checker(current_user: models.User = Depends(get_current_user)) -> models.User:
        user_role = getattr(current_user, "role", "student")
        if user_role not in allowed_roles and "admin" not in user_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: requires one of {allowed_roles} roles",
            )
        return current_user
    return role_checker


# --- In-Memory Rate Limiter ---

class SimpleRateLimiter:
    """
    Sliding window in-memory rate limiter.
    For production, this would be backed by Redis or an API gateway.
    """
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, List[float]] = defaultdict(list)

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        timestamps = self.requests[key]
        # Keep only timestamps within window
        self.requests[key] = [t for t in timestamps if now - t < self.window_seconds]
        if len(self.requests[key]) >= self.max_requests:
            return False
        self.requests[key].append(now)
        return True


# OTP rate limiter: 5 requests per 5 minutes per phone
otp_limiter = SimpleRateLimiter(max_requests=5, window_seconds=300)
# Chat rate limiter: 20 messages per hour per user (Launch requirement)
chat_hourly_limiter = SimpleRateLimiter(max_requests=20, window_seconds=3600)
chat_limiter = chat_hourly_limiter


# --- OTP Store ---

otp_store: Dict[str, dict] = {}
OTP_TTL_MINUTES = 5
