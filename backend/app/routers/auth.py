"""Auth router: register / login / me.

Login is username + password. The same field also accepts an email address
as a fallback, so existing users who only know their email are not locked
out — but the form only asks for a username. The admin account is seeded
from the environment (see auth.seed_admin) and never registers; a regular
user registering with the admin email does NOT become admin.
"""
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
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


# ---- login security: brute-force lockout --------------------------------
# Max 4 wrong-password tries per account+IP, showing tries left each time;
# after the 4th failure login is locked for 1 hour. A successful login
# clears the counter. All queries are parameterized, so SQL injection
# strings in the username/password are treated as plain text, never SQL.
MAX_LOGIN_TRIES = 4
LOCKOUT_MINUTES = 60


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _lock_remaining_minutes(conn, ident: str, ip: str) -> int:
    row = conn.execute(
        "SELECT locked_until FROM login_attempts WHERE identifier = ? AND ip = ?",
        (ident, ip)).fetchone()
    if not row or not row["locked_until"]:
        return 0
    try:
        until = datetime.fromisoformat(row["locked_until"])
    except ValueError:
        return 0
    remaining = (until - datetime.now(timezone.utc)).total_seconds()
    return max(0, int(remaining // 60) + (1 if remaining % 60 else 0)) if remaining > 0 else 0


def _record_failed_login(conn, ident: str, ip: str) -> int:
    """Returns tries left after this failure (0 = now locked)."""
    row = conn.execute(
        "SELECT failed_count, locked_until FROM login_attempts "
        "WHERE identifier = ? AND ip = ?", (ident, ip)).fetchone()
    count = (row["failed_count"] if row else 0) + 1
    locked_until = None
    if count >= MAX_LOGIN_TRIES:
        locked_until = (datetime.now(timezone.utc)
                        + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
    conn.execute(
        """INSERT INTO login_attempts (identifier, ip, failed_count, locked_until, last_attempt)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(identifier, ip) DO UPDATE SET
             failed_count=excluded.failed_count,
             locked_until=excluded.locked_until,
             last_attempt=excluded.last_attempt""",
        (ident, ip, count, locked_until, now_iso()))
    conn.commit()
    return max(0, MAX_LOGIN_TRIES - count)


def _clear_failed_logins(conn, ident: str, ip: str):
    conn.execute("DELETE FROM login_attempts WHERE identifier = ? AND ip = ?",
                 (ident, ip))
    conn.commit()


@router.post("/login")
def login(body: LoginIn, request: Request):
    ident = (body.identifier or body.email or "").strip()
    if not ident:
        raise HTTPException(status_code=400, detail="Enter your username")
    ip = _client_ip(request)
    key = ident.lower()
    conn = connect()
    try:
        locked = _lock_remaining_minutes(conn, key, ip)
        if locked:
            raise HTTPException(status_code=429, detail=(
                f"Too many wrong password tries. Login is locked — "
                f"try again after {locked} minute{'s' if locked != 1 else ''}."))
        # Username first, then email as a fallback for existing users.
        # Parameterized queries only: injection text can never become SQL.
        row = conn.execute("SELECT * FROM users WHERE lower(username) = ?",
                           (key,)).fetchone()
        if row is None and "@" in ident:
            row = conn.execute("SELECT * FROM users WHERE email = ?",
                               (key,)).fetchone()
        user = row_to_dict(row) if row is not None else None
        if user is not None and not user.get("is_active"):
            raise HTTPException(status_code=401, detail="Account deactivated")
        if user is None or not verify_password(body.password, user["password_hash"]):
            tries_left = _record_failed_login(conn, key, ip)
            if tries_left == 0:
                raise HTTPException(status_code=429, detail=(
                    "Too many wrong password tries. Login is locked for "
                    f"{LOCKOUT_MINUTES} minutes — try again later."))
            raise HTTPException(status_code=401, detail=(
                f"Wrong username or password. {tries_left} "
                f"tr{'ies' if tries_left != 1 else 'y'} left."))
        _clear_failed_logins(conn, key, ip)
        return {"token": create_token(user), "user": user_public(user)}
    finally:
        conn.close()


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user_public(user)
