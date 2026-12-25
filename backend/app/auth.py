"""Auth: pbkdf2 password hashing + JWT (PyJWT)."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import connect, row_to_dict

# Never fall back to a known/guessable secret: with a published default
# anyone could forge an admin token. When JWT_SECRET is not set, use a
# random per-process secret (tokens simply stop working on restart, the
# same trade-off crypto.py makes for FERNET_KEY) and warn loudly.
JWT_SECRET = (os.environ.get("JWT_SECRET") or "").strip()
if not JWT_SECRET:
    JWT_SECRET = secrets.token_urlsafe(48)
    print("WARNING: JWT_SECRET is not set — using a random per-process "
          "secret. Logins will not survive a restart. Set JWT_SECRET in "
          "the backend environment.")
JWT_ALG = "HS256"

# Session expiry (Muhammad's security requirement, 2026-12-25): nobody
# stays logged in forever. A token dies after an IDLE window with no
# activity (the frontend refreshes it while the person is actively
# using the site — see POST /api/auth/refresh), and never lives past an
# ABSOLUTE cap counted from the original login, however active. Admin
# sessions are deliberately short; user sessions are longer but still
# end the same day, so opening the site tomorrow asks for login again.
# Expiry only ends the session — the account, roadmap and all data stay
# saved in the database and come back on the next login.
ADMIN_IDLE_MINUTES = 15
ADMIN_ABSOLUTE_MINUTES = 2 * 60
USER_IDLE_MINUTES = 2 * 60
USER_ABSOLUTE_MINUTES = 12 * 60


def session_limits(user: dict) -> tuple[int, int]:
    """(idle_minutes, absolute_minutes) for this account."""
    if user.get("is_admin"):
        return ADMIN_IDLE_MINUTES, ADMIN_ABSOLUTE_MINUTES
    return USER_IDLE_MINUTES, USER_ABSOLUTE_MINUTES

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
    return f"pbkdf2$sha256$200000${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, _, iters, salt, hexdk = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(dk.hex(), hexdk)
    except Exception:
        return False


def create_token(user: dict, auth_time: int | None = None) -> str:
    """Issue a session token. ``exp`` is the idle deadline (now + idle
    window); ``abs_exp`` is the hard cap from the original login
    (``auth_time``). A refresh passes the original ``auth_time`` so the
    absolute cap never moves — activity extends idle time only."""
    now = datetime.now(timezone.utc)
    now_ts = int(now.timestamp())
    idle_minutes, absolute_minutes = session_limits(user)
    if auth_time is None:
        auth_time = now_ts
    abs_exp = auth_time + absolute_minutes * 60
    exp = min(now_ts + idle_minutes * 60, abs_exp)
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "username": user.get("username"),
        "name": user["name"],
        "is_admin": bool(user.get("is_admin")),
        "iat": now,
        "exp": exp,
        "auth_time": auth_time,
        "abs_exp": abs_exp,
        "idle_minutes": idle_minutes,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def user_public(u: dict) -> dict:
    return {"id": u["id"], "name": u["name"], "username": u.get("username"),
            "email": u["email"], "plan": u.get("plan") or "free",
            "is_admin": bool(u.get("is_admin"))}


def seed_admin() -> dict | None:
    """Create the admin account from the environment on startup (login-only:
    the admin never registers). ADMIN_USERNAME (default 'Admin'),
    ADMIN_PASSWORD (required to seed a new admin — from the environment
    only, never a default) and ADMIN_EMAIL (default admin@hunar.app).
    An existing admin keeps its stored password (panel changes survive
    restarts); is_admin is ensured. Returns the admin
    user dict, or None when no account was created."""
    from .db import now_iso

    username = (os.environ.get("ADMIN_USERNAME") or "Admin").strip() or "Admin"
    password = (os.environ.get("ADMIN_PASSWORD") or "").strip()
    email = (os.environ.get("ADMIN_EMAIL") or "admin@hunar.app").strip().lower() or "admin@hunar.app"
    if not password:
        print("WARNING: ADMIN_PASSWORD is not set — no admin account was created. "
              "Set ADMIN_PASSWORD in backend/.env to enable the admin login.")
        return None
    conn = connect()
    try:
        # The admin is identified by its username (case-insensitive) or its
        # email. A regular user who registered through the register form must
        # NEVER be promoted — the admin exists only via this seed.
        row = conn.execute(
            "SELECT * FROM users WHERE lower(username) = ?", (username.lower(),)).fetchone()
        if row is None:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row is not None:
            user = row_to_dict(row)
            if not user.get("is_admin"):
                print(f"WARNING: username '{username}' / email '{email}' is already taken by a "
                      "non-admin user — the admin account was NOT created. Rename that user or "
                      "change ADMIN_USERNAME / ADMIN_EMAIL.")
                return None
            # Existing admin: keep the stored password — a password changed
            # in the Admin Panel must survive restarts (it used to be
            # silently overwritten from the env on every startup). The env
            # password only seeds a NEW admin (e.g. fresh/ephemeral DB).
            conn.execute(
                "UPDATE users SET username = ?, email = ?, is_admin = 1 WHERE id = ?",
                (username, email, user["id"]),
            )
            conn.commit()
            user = row_to_dict(conn.execute(
                "SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
            print(f"Admin account ready (username '{username}').")
            return user
        cur = conn.execute(
            """INSERT INTO users (name, username, email, password_hash, plan, is_admin, created_at)
               VALUES (?, ?, ?, ?, 'free', 1, ?)""",
            (username, username, email, hash_password(password), now_iso()),
        )
        conn.commit()
        user = row_to_dict(conn.execute(
            "SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())
        print(f"Admin account created (username '{username}').")
        return user
    finally:
        conn.close()


def _decode_and_load(credentials):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401,
                            detail="Session expired. Please log in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    # Session claims are mandatory. Tokens issued before session expiry
    # existed (7-day tokens with no auth_time/abs_exp) are dead on
    # purpose: everyone logs in once more and gets a bounded session.
    try:
        auth_time = int(payload["auth_time"])
        abs_exp = int(payload["abs_exp"])
        idle_minutes = int(payload["idle_minutes"])
        exp = int(payload["exp"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401,
                            detail="Session expired. Please log in again.")
    now_ts = int(datetime.now(timezone.utc).timestamp())
    if abs_exp <= now_ts or auth_time > now_ts + 60 or exp > abs_exp + 60:
        raise HTTPException(status_code=401,
                            detail="Session expired. Please log in again.")
    # A malformed subject (missing / non-numeric / beyond SQLite's int64)
    # is simply an invalid token — never a 500.
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token")
    if not 1 <= user_id <= 2**63 - 1:
        raise HTTPException(status_code=401, detail="Invalid token")
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=401, detail="User not found")
    user = row_to_dict(row)
    if not user.get("is_active"):
        raise HTTPException(status_code=401, detail="Account deactivated")
    # The token's idle window must match the account's current role: an
    # admin can never ride a long user session (or vice versa). A role
    # change mid-session simply means logging in again.
    expected_idle, expected_absolute = session_limits(user)
    if idle_minutes != expected_idle or \
            abs_exp - auth_time > expected_absolute * 60 + 60:
        raise HTTPException(status_code=401,
                            detail="Session expired. Please log in again.")
    return user, payload


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    user, _payload = _decode_and_load(credentials)
    return user


def get_current_session(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    """(user, token payload) — for the session refresh endpoint."""
    return _decode_and_load(credentials)


def require_admin(user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    return user
