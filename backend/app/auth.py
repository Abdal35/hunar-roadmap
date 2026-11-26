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

JWT_SECRET = os.environ.get("JWT_SECRET", "change-me-dev-only")
JWT_ALG = "HS256"
JWT_EXP_DAYS = 7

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


def create_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "username": user.get("username"),
        "name": user["name"],
        "is_admin": bool(user.get("is_admin")),
        "iat": now,
        "exp": now + timedelta(days=JWT_EXP_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def user_public(u: dict) -> dict:
    return {"id": u["id"], "name": u["name"], "username": u.get("username"),
            "email": u["email"], "plan": u.get("plan") or "free",
            "is_admin": bool(u.get("is_admin"))}


def seed_admin() -> dict | None:
    """Create the admin account from the environment on startup (login-only:
    the admin never registers). ADMIN_USERNAME (default 'Admin'),
    ADMIN_PASSWORD (required — from the environment only, never a default)
    and ADMIN_EMAIL (default admin@hunar.app). If ADMIN_PASSWORD is not set,
    no admin account is created and a clear warning is logged. If the admin
    already exists, its password is left alone (only is_admin is ensured).
    Returns the admin user dict, or None when no account was created."""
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
        # The admin is identified by its username. A regular user who
        # registered through the register form must NEVER be promoted —
        # the admin exists only via this seed.
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if row is not None:
            user = row_to_dict(row)
            if user.get("is_admin"):
                print(f"Admin account ready (username '{username}').")
                return user
            print(f"WARNING: username '{username}' is already taken by a non-admin user — "
                  "the admin account was NOT created. Rename that user or change ADMIN_USERNAME.")
            return None
        # The admin email must not belong to a regular user either.
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row is not None:
            user = row_to_dict(row)
            if user.get("is_admin"):
                print(f"Admin account ready (username '{user.get('username') or username}').")
                return user
            print("WARNING: the admin email is already registered to a non-admin user — "
                  "the admin account was NOT created. Remove that user or change ADMIN_EMAIL.")
            return None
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


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (int(payload["sub"]),)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=401, detail="User not found")
    user = row_to_dict(row)
    if not user.get("is_active"):
        raise HTTPException(status_code=401, detail="Account deactivated")
    return user


def require_admin(user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    return user
