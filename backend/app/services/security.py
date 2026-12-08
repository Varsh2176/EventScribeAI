import re
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import settings
from ..db import db_session, row_to_dict


bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str, role: str, name: str, remember: bool = False) -> str:
    minutes = 60 * 24 * 14 if remember else min(settings.jwt_expire_minutes, 60 * 12)
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "name": name,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        ) from exc


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any] | None:
    if creds is None:
        return None
    return decode_access_token(creds.credentials)


def validate_new_password(password: str) -> None:
    if len(password) < 8 or len(password) > 128:
        raise HTTPException(status_code=400, detail="Password must be 8 to 128 characters")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise HTTPException(status_code=400, detail="Password must include a letter and a number")


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    payload = decode_access_token(creds.credentials)
    with db_session() as conn:
        user = row_to_dict(conn.execute("SELECT id, email, name, role FROM users WHERE id = ?", (payload["sub"],)).fetchone())
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


# Sensitive information detection and masking (runs before any external LLM call)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,5}\b")
AADHAAR_RE = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")


def mask_sensitive_text(text: str) -> tuple[str, int]:
    """Masks emails, phone numbers, Aadhaar-like 12-digit IDs, and PAN numbers before LLM transmission."""
    if not text:
        return "", 0
    count = 0

    def _sub(pattern: re.Pattern[str], label: str, s: str) -> str:
        nonlocal count
        matches = pattern.findall(s)
        count += len(matches)
        return pattern.sub(label, s)

    masked = _sub(EMAIL_RE, "[MASKED_EMAIL]", text)
    masked = _sub(AADHAAR_RE, "[MASKED_GOV_ID]", masked)
    masked = _sub(PAN_RE, "[MASKED_TAX_ID]", masked)
    masked = _sub(PHONE_RE, "[MASKED_PHONE]", masked)
    return masked, count
