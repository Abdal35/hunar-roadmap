"""Auth router: register / login / me."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from ..auth import create_token, get_current_user, hash_password, maybe_promote_admin, user_public, verify_password
from ..db import connect, log_activity, now_iso, row_to_dict

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


@router.post("/register")
def register(body: RegisterIn):
    if len(body.password) < 4:
        raise HTTPException(status_code=400, detail="Password too short")
    conn = connect()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?",
                                (body.email.lower(),)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (body.name.strip(), body.email.lower(), hash_password(body.password), now_iso()),
        )
        user_id = cur.lastrowid
        log_activity(conn, user_id, "user_registered", f"New user: {body.name}")
        conn.commit()
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        user = maybe_promote_admin(conn, user)
        return {"token": create_token(user), "user": user_public(user)}
    finally:
        conn.close()


@router.post("/login")
def login(body: LoginIn):
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?",
                           (body.email.lower(),)).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        user = row_to_dict(row)
        if not user.get("is_active"):
            raise HTTPException(status_code=401, detail="Account deactivated")
        if not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        user = maybe_promote_admin(conn, user)
        return {"token": create_token(user), "user": user_public(user)}
    finally:
        conn.close()


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user_public(user)
