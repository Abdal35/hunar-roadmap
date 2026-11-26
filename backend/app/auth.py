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
        "name": user["name"],
        "is_admin": bool(user.get("is_admin")),
        "iat": now,
        "exp": now + timedelta(days=JWT_EXP_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def user_public(u: dict) -> dict:
    return {"id": u["id"], "name": u["name"], "email": u["email"],
            "is_admin": bool(u.get("is_admin"))}


def maybe_promote_admin(conn, user: dict) -> dict:
    """If ADMIN_EMAIL env matches this user's email, promote to admin once."""
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    if admin_email and user["email"].lower() == admin_email and not user.get("is_admin"):
        conn.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (user["id"],))
        conn.commit()
        user = dict(user)
        user["is_admin"] = 1
    return user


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
