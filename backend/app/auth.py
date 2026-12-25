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
    no admin account is created and a clear warning is logged. The env is
    the source of truth: when the admin already exists, its password is
    synced from ADMIN_PASSWORD (so a changed env password, or a DB restored
    from a backup, still logs in) and is_admin is ensured. Returns the admin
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
            # The env is the source of truth: sync the password (so a changed
            # ADMIN_PASSWORD, or a DB restored from a backup, still logs in),
            # ensure is_admin, and normalise the username to the env value.
            conn.execute(
                "UPDATE users SET username = ?, email = ?, password_hash = ?, is_admin = 1 WHERE id = ?",
                (username, email, hash_password(password), user["id"]),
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


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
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
    return user


def require_admin(user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    return user
