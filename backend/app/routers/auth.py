"""Auth router: register / login / me.

Login is username + password. The same field also accepts an email address
as a fallback, so existing users who only know their email are not locked
out — but the form only asks for a username. The admin account is seeded
from the environment (see auth.seed_admin) and never registers; a regular
user registering with the admin email does NOT become admin.
"""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from ..auth import create_token, get_current_user, hash_password, user_public, verify_password
from ..db import connect, log_activity, now_iso, row_to_dict

router = APIRouter(prefix="/api/auth", tags=["auth"])

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")


def _valid_username(username: str) -> str | None:
    """Returns an error message, or None when the username is fine."""
    u = (username or "").strip()
    if not _USERNAME_RE.match(u):
        return ("Username must be 3-30 characters, letters, numbers, underscore "
                "or dot only — no spaces.")
    return None


class RegisterIn(BaseModel):
    name: str
    username: str
    email: EmailStr
    password: str


class LoginIn(BaseModel):
    identifier: str | None = None
    email: str | None = None  # legacy alias for identifier
    password: str


@router.post("/register")
def register(body: RegisterIn):
    if len(body.password) < 4:
        raise HTTPException(status_code=400, detail="Password too short")
    err = _valid_username(body.username)
    if err:
        raise HTTPException(status_code=400, detail=err)
    username = body.username.strip()
    conn = connect()
    try:
        taken = conn.execute(
            "SELECT id FROM users WHERE lower(username) = ?",
            (username.lower(),)).fetchone()
        if taken:
            raise HTTPException(status_code=400, detail="Username is already taken")
        existing = conn.execute("SELECT id FROM users WHERE email = ?",
                                (body.email.lower(),)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")
        cur = conn.execute(
            "INSERT INTO users (name, username, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (body.name.strip(), username, body.email.lower(),
             hash_password(body.password), now_iso()),
        )
        user_id = cur.lastrowid
        log_activity(conn, user_id, "user_registered", f"New user: {body.name}")
        conn.commit()
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        return {"token": create_token(user), "user": user_public(user)}
    finally:
        conn.close()


@router.post("/login")
def login(body: LoginIn):
    ident = (body.identifier or body.email or "").strip()
    if not ident:
        raise HTTPException(status_code=400, detail="Enter your username")
    conn = connect()
    try:
        # Username first, then email as a fallback for existing users.
        row = conn.execute("SELECT * FROM users WHERE lower(username) = ?",
                           (ident.lower(),)).fetchone()
        if row is None and "@" in ident:
            row = conn.execute("SELECT * FROM users WHERE email = ?",
                               (ident.lower(),)).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid username or password")
        user = row_to_dict(row)
        if not user.get("is_active"):
            raise HTTPException(status_code=401, detail="Account deactivated")
        if not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid username or password")
        return {"token": create_token(user), "user": user_public(user)}
    finally:
        conn.close()


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user_public(user)
