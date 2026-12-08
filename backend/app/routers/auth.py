import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from ..db import db_session, row_to_dict, utcnow_iso
from ..models import ProfileUpdate, UserLogin, UserRegister
from ..services.security import (
    create_access_token,
    get_current_user,
    hash_password,
    validate_new_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL_OK = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _token_response(user_id: str, email: str, name: str, role: str, remember: bool = False) -> dict:
    token = create_access_token(user_id, email, role, name, remember=remember)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "email": email, "name": name, "role": role},
    }


@router.post("/register")
def register(payload: UserRegister):
    email = payload.email.strip().lower()
    name = payload.name.strip()
    if not name or len(name) > 120:
        raise HTTPException(status_code=400, detail="Enter your full name")
    if not EMAIL_OK.match(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address")
    validate_new_password(payload.password)
    with db_session() as conn:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        uid = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, email, name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (uid, email, name, "organizer", hash_password(payload.password), utcnow_iso()),
        )
    return _token_response(uid, email, name, "organizer", remember=False)


@router.post("/login")
def login(payload: UserLogin):
    email = payload.email.strip().lower()
    with db_session() as conn:
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone())
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return _token_response(user["id"], user["email"], user["name"], user["role"], remember=payload.remember)


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}


@router.put("/profile")
def update_profile(payload: ProfileUpdate, user: dict = Depends(get_current_user)):
    name = (payload.name or "").strip() or user["name"]
    if len(name) > 120:
        raise HTTPException(status_code=400, detail="Name is too long")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
        if not row:
            raise HTTPException(status_code=401, detail="User not found")
        if payload.new_password:
            if not payload.current_password or not verify_password(payload.current_password, row["password_hash"]):
                raise HTTPException(status_code=400, detail="Current password is incorrect")
            validate_new_password(payload.new_password)
            conn.execute(
                "UPDATE users SET name = ?, password_hash = ? WHERE id = ?",
                (name, hash_password(payload.new_password), user["id"]),
            )
        else:
            conn.execute("UPDATE users SET name = ? WHERE id = ?", (name, user["id"]))
    return {"user": {"id": user["id"], "email": user["email"], "name": name, "role": user["role"]}}


@router.post("/logout")
def logout():
    return {"ok": True}
