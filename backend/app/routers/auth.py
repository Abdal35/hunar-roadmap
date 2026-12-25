"""Auth router: register / login / me.

Login is username + password. The same field also accepts an email address
as a fallback, so existing users who only know their email are not locked
out — but the form only asks for a username. The admin account is seeded
from the environment (see auth.seed_admin) and never registers; a regular
user registering with the admin email does NOT become admin.
"""
import logging
import re
from datetime import datetime, timedelta, timezone

log = logging.getLogger("hunar.auth")

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field

from ..auth import (create_token, get_current_session, get_current_user,
                    hash_password, session_limits, user_public, verify_password)
from ..db import connect, log_activity, now_iso, row_to_dict
from ..site_settings import get_site_setting, public_site_settings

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
    name: str = Field(max_length=100)
    username: str = Field(max_length=30)
    email: EmailStr
    password: str = Field(max_length=256)


class LoginIn(BaseModel):
    identifier: str | None = Field(default=None, max_length=254)
    email: str | None = Field(default=None, max_length=254)  # legacy alias
    password: str = Field(max_length=256)
    # Admin login page sets this: only an admin account may sign in
    # there — a regular user's correct password gets no token at all.
    admin_only: bool = False



def _auth_response(user: dict, auth_time: int | None = None) -> dict:
    idle_minutes, absolute_minutes = session_limits(user)
    return {"token": create_token(user, auth_time=auth_time),
            "user": user_public(user),
            "session": {"idle_minutes": idle_minutes,
                        "absolute_minutes": absolute_minutes}}


@router.post("/register")
def register(body: RegisterIn):
    conn0 = connect()
    try:
        if not get_site_setting(conn0, "registration_open"):
            raise HTTPException(status_code=403, detail="Registration is closed right now. Please contact Customer Service.")
        min_len = get_site_setting(conn0, "min_password_length")
    finally:
        conn0.close()
    if len(body.password) < min_len:
        raise HTTPException(status_code=400, detail=f"Password must be at least {min_len} characters")
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="Name is required")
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
        return _auth_response(user)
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
    # X-Forwarded-For is client-controlled unless a trusted proxy strips
    # it, so trusting it let an attacker rotate the header and never hit
    # the lockout. Use the real connection address only; behind the
    # hosting proxy every client shares the proxy address, and the
    # lockout key still includes the account identifier, so the lock
    # stays per-account either way.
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
    max_tries = get_site_setting(conn, "login_max_tries")
    lock_minutes = get_site_setting(conn, "login_lockout_minutes")
    locked_until = None
    if count >= max_tries:
        locked_until = (datetime.now(timezone.utc)
                        + timedelta(minutes=lock_minutes)).isoformat()
    conn.execute(
        """INSERT INTO login_attempts (identifier, ip, failed_count, locked_until, last_attempt)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(identifier, ip) DO UPDATE SET
             failed_count=excluded.failed_count,
             locked_until=excluded.locked_until,
             last_attempt=excluded.last_attempt""",
        (ident, ip, count, locked_until, now_iso()))
    conn.commit()
    return max(0, get_site_setting(conn, "login_max_tries") - count)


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
                    f"{get_site_setting(conn, 'login_lockout_minutes')} minutes — try again later."))
            raise HTTPException(status_code=401, detail=(
                f"Wrong username or password. {tries_left} "
                f"tr{'ies' if tries_left != 1 else 'y'} left."))
        _clear_failed_logins(conn, key, ip)
        if body.admin_only and not user.get("is_admin"):
            raise HTTPException(status_code=403, detail=(
                "Not an admin account — this account cannot enter "
                "the admin panel."))
        return _auth_response(user)
    finally:
        conn.close()


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user_public(user)


@router.post("/refresh")
def refresh(session=Depends(get_current_session)):
    """Slide the idle deadline while the person is actively using the
    site. Only a still-valid token can refresh, and the absolute cap
    from the original login never moves — once it passes (or the idle
    window lapses), the next call is a 401 and login is required again.
    Account/roadmap/data are untouched; only the session ends."""
    user, payload = session
    return _auth_response(user, auth_time=int(payload["auth_time"]))


@router.delete("/me")
def delete_me(user: dict = Depends(get_current_user)):
    """Delete my own account and all my data (Settings -> Delete account)."""
    conn = connect()
    try:
        if user.get("is_admin"):
            admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE is_admin = 1").fetchone()[0]
            if admins <= 1:
                raise HTTPException(status_code=400,
                                    detail="Cannot delete the last admin account")
        uid = user["id"]
        conn.execute(
            "DELETE FROM chat_messages WHERE thread_id IN "
            "(SELECT id FROM chat_threads WHERE user_id = ?)", (uid,))
        for table in ("chat_threads", "chat_state", "profiles", "user_roadmaps",
                      "tasks", "submissions", "progress", "activity"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


# ---- forgot password (email verification code) + Google sign-in --------
import hashlib
import hmac as _hmac
import secrets as _secrets

from .. import mailer


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    code: str = Field(max_length=20)
    new_password: str = Field(max_length=256)


class GoogleIn(BaseModel):
    credential: str = Field(max_length=4096)


@router.get("/config")
def auth_config():
    """Public config so the login page only shows buttons that truly work."""
    conn = connect()
    try:
        cfg = mailer.integrations(conn)
        site = public_site_settings(conn)
        return {"google_client_id": cfg["google_client_id"] if site["google_signin_enabled"] else "",
                "email_reset_enabled": mailer.email_configured(conn) and site["forgot_password_enabled"],
                "site": site}
    finally:
        conn.close()


@router.post("/forgot-password")
def forgot_password(body: ForgotIn):
    email = body.email.lower()
    conn = connect()
    try:
        if not get_site_setting(conn, "forgot_password_enabled"):
            raise HTTPException(status_code=503, detail="Forgot password is turned off right now. Please contact Customer Service.")
        if not mailer.email_configured(conn):
            raise HTTPException(status_code=503, detail=(
                "Email service is not set up yet. Please contact Customer Service."))
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if row is not None:
            # Cooldown + hourly cap: without these, anyone could mail-bomb
            # an address and reset the attempts counter for unlimited
            # code-guessing rounds. Same reply either way (no probing).
            now = datetime.now(timezone.utc)
            conn.execute(
                "DELETE FROM password_reset_requests WHERE created_at < ?",
                ((now - timedelta(hours=1)).isoformat(),))
            recent = conn.execute(
                "SELECT created_at FROM password_reset_requests "
                "WHERE email = ? ORDER BY created_at DESC", (email,)).fetchall()
            if recent and (now - datetime.fromisoformat(
                    recent[0]["created_at"])).total_seconds() < 60:
                conn.commit()
                return {"ok": True, "message": "If this email is registered, a 6-digit code has been sent to it."}
            if len(recent) >= 5:
                conn.commit()
                return {"ok": True, "message": "If this email is registered, a 6-digit code has been sent to it."}
            conn.execute(
                "INSERT INTO password_reset_requests (email, created_at) VALUES (?, ?)",
                (email, now.isoformat()))
            code = f"{_secrets.randbelow(1000000):06d}"
            reset_minutes = get_site_setting(conn, "reset_code_minutes")
            expires = (datetime.now(timezone.utc) + timedelta(minutes=reset_minutes)).isoformat()
            conn.execute(
                """INSERT INTO password_resets (email, code_hash, expires_at, attempts, created_at)
                   VALUES (?, ?, ?, 0, ?)
                   ON CONFLICT(email) DO UPDATE SET code_hash=excluded.code_hash,
                     expires_at=excluded.expires_at, attempts=0,
                     created_at=excluded.created_at""",
                (email, hashlib.sha256(code.encode()).hexdigest(), expires, now_iso()))
            conn.commit()
            try:
                mailer.send_email(
                    email, "Hunar — password reset code",
                    f"Your Hunar password reset code is: {code}\n\n"
                    f"It is valid for {reset_minutes} minutes. If you did not ask for this, "
                    "ignore this email — your password will not change.")
            except Exception:
                # Log the real SMTP error (never the code) so a blocked
                # port / wrong app password is diagnosable from logs.
                log.exception("password reset email failed to send")
                raise HTTPException(status_code=502, detail=(
                    "Could not send the email right now. Please try again later."))
        # Same reply whether or not the account exists (no email probing).
        return {"ok": True, "message": "If this email is registered, a 6-digit code has been sent to it."}
    finally:
        conn.close()


@router.post("/reset-password")
def reset_password(body: ResetIn):
    email = body.email.lower()
    conn = connect()
    min_len = get_site_setting(conn, "min_password_length")
    if len(body.new_password) < min_len:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Password must be at least {min_len} characters")
    try:
        row = conn.execute("SELECT * FROM password_resets WHERE email = ?",
                           (email,)).fetchone()
        if row is None:
            raise HTTPException(status_code=400, detail="No reset code found. Request a new code.")
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            conn.execute("DELETE FROM password_resets WHERE email = ?", (email,))
            conn.commit()
            raise HTTPException(status_code=400, detail="Code expired. Request a new code.")
        if row["attempts"] >= 5:
            conn.execute("DELETE FROM password_resets WHERE email = ?", (email,))
            conn.commit()
            raise HTTPException(status_code=429, detail="Too many wrong codes. Request a new code.")
        if not _hmac.compare_digest(
                hashlib.sha256(body.code.strip().encode()).hexdigest(),
                row["code_hash"]):
            conn.execute("UPDATE password_resets SET attempts = attempts + 1 WHERE email = ?",
                         (email,))
            conn.commit()
            raise HTTPException(status_code=400, detail="Wrong code. Check your email and try again.")
        conn.execute("UPDATE users SET password_hash = ? WHERE email = ?",
                     (hash_password(body.new_password), email))
        conn.execute("DELETE FROM password_resets WHERE email = ?", (email,))
        conn.execute("DELETE FROM login_attempts WHERE identifier = ?", (email,))
        conn.commit()
        return {"ok": True, "message": "Password changed. You can log in now."}
    finally:
        conn.close()


@router.post("/google")
def google_login(body: GoogleIn):
    """Real Google sign-in: verify the ID token with Google, then find or
    create the account automatically."""
    import httpx
    conn = connect()
    try:
        if not get_site_setting(conn, "google_signin_enabled"):
            raise HTTPException(status_code=503, detail="Google sign-in is turned off right now.")
        client_id = mailer.integrations(conn)["google_client_id"]
        if not client_id:
            raise HTTPException(status_code=503, detail="Google sign-in is not set up yet.")
        try:
            resp = httpx.get("https://oauth2.googleapis.com/tokeninfo",
                             params={"id_token": body.credential}, timeout=15)
            info = resp.json()
        except Exception:
            raise HTTPException(status_code=502, detail="Could not verify with Google. Try again.")
        if resp.status_code != 200 or info.get("aud") != client_id \
                or info.get("email_verified") not in ("true", True):
            raise HTTPException(status_code=401, detail="Google sign-in failed. Try again.")
        email = (info.get("email") or "").lower()
        name = (info.get("name") or email.split("@")[0]).strip()
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row is None and not get_site_setting(conn, "registration_open"):
            raise HTTPException(status_code=403, detail="Registration is closed right now. Please contact Customer Service.")
        if row is None:
            base = re.sub(r"[^A-Za-z0-9_.]", "", email.split("@")[0])[:24] or "user"
            username, n = base, 1
            while conn.execute("SELECT id FROM users WHERE lower(username) = ?",
                               (username.lower(),)).fetchone():
                n += 1
                username = f"{base}{n}"
            cur = conn.execute(
                "INSERT INTO users (name, username, email, password_hash, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, username, email, hash_password(_secrets.token_urlsafe(24)), now_iso()))
            log_activity(conn, cur.lastrowid, "user_registered", f"New user (Google): {name}")
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        user = row_to_dict(row)
        if not user.get("is_active"):
            raise HTTPException(status_code=401, detail="Account deactivated")
        return _auth_response(user)
    finally:
        conn.close()
