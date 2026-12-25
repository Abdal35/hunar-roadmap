"""Session-expiry tests (Muhammad's security requirement, 2026-12-25).

Nobody stays logged in forever: admin idle 15 min / absolute 2 h, user
idle 2 h / absolute 12 h. Activity refreshes the idle deadline only;
the absolute cap from the original login never moves. Old 7-day tokens
(no session claims) are dead. Expiry ends only the session — the
account, profile and chat data stay in the database and return on the
next login.

Runs against a throwaway temp DB; the real backend/hunar.db is untouched.
Run: python -m pytest backend/tests/test_session_expiry.py -q
or plain: python backend/tests/test_session_expiry.py
"""
import os
import sys
import tempfile
import time

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-session-tests"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-session-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")  # never the real hunar.db

import jwt as pyjwt  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth  # noqa: E402
from app.main import app  # noqa: E402

_client = None
_state = {}


def client():
    global _client
    if _client is None:
        _client = TestClient(app, raise_server_exceptions=False)
        _client.__enter__()  # startup: init_db + seed admin on the temp DB
        r = _client.post("/api/auth/register", json={
            "name": "Alice", "username": "alice1",
            "email": "alice@example.com", "password": "alicepass"})
        assert r.status_code == 200, r.text
        _state["user_token"] = r.json()["token"]
        _state["user_id"] = r.json()["user"]["id"]
        _state["user_session"] = r.json()["session"]
        r = _client.post("/api/auth/login", json={
            "identifier": "Admin", "password": "AdminPass123!"})
        assert r.status_code == 200, r.text
        _state["admin_token"] = r.json()["token"]
        _state["admin_id"] = r.json()["user"]["id"]
        _state["admin_session"] = r.json()["session"]
    return _client


def claims(token):
    return pyjwt.decode(token, options={"verify_signature": False})


def h(token):
    return {"Authorization": f"Bearer {token}"}


def forge(user_id, is_admin, auth_time, exp, abs_exp, idle_minutes):
    return pyjwt.encode(
        {"sub": str(user_id), "email": "x@example.com", "username": "x",
         "name": "X", "is_admin": is_admin, "iat": auth_time, "exp": exp,
         "auth_time": auth_time, "abs_exp": abs_exp,
         "idle_minutes": idle_minutes},
        auth.JWT_SECRET, algorithm=auth.JWT_ALG)


def test_login_tokens_are_bounded():
    client()
    assert _state["admin_session"] == {"idle_minutes": 15,
                                       "absolute_minutes": 120}
    assert _state["user_session"] == {"idle_minutes": 120,
                                      "absolute_minutes": 720}
    for token, idle, absolute in ((_state["admin_token"], 15, 120),
                                  (_state["user_token"], 120, 720)):
        p = claims(token)
        assert p["idle_minutes"] == idle
        assert p["abs_exp"] - p["auth_time"] == absolute * 60
        assert 0 < p["exp"] - p["auth_time"] <= idle * 60 + 5


def test_expired_and_old_tokens_rejected():
    c = client()
    now = int(time.time())
    uid, aid = _state["user_id"], _state["admin_id"]
    # Idle window lapsed (still inside the absolute cap).
    idle_dead = forge(uid, False, now - 3 * 3600, now - 60,
                      now + 9 * 3600, 120)
    # Absolute cap passed.
    abs_dead = forge(aid, True, now - 3 * 3600, now + 600,
                     now - 60, 15)
    # Pre-expiry 7-day token: no session claims at all.
    old = pyjwt.encode(
        {"sub": str(uid), "email": "alice@example.com", "username": "alice1",
         "name": "Alice", "is_admin": False, "iat": now,
         "exp": now + 7 * 86400},
        auth.JWT_SECRET, algorithm=auth.JWT_ALG)
    # Admin riding a long user idle window.
    wrong_idle = forge(aid, True, now, now + 2 * 3600, now + 12 * 3600, 120)
    for token in (idle_dead, old):
        assert c.get("/api/auth/me", headers=h(token)).status_code == 401
        assert c.get("/api/profile", headers=h(token)).status_code == 401
    for token in (abs_dead, wrong_idle):
        assert c.get("/api/admin/stats", headers=h(token)).status_code == 401
    # Refresh cannot resurrect any of them.
    for token in (idle_dead, abs_dead, old, wrong_idle):
        assert c.post("/api/auth/refresh",
                      headers=h(token)).status_code == 401
    # No token at all: protected APIs stay shut.
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/admin/stats").status_code == 401


def test_refresh_slides_idle_but_not_absolute_cap():
    c = client()
    now = int(time.time())
    # Admin logged in 100 min ago: idle deadline near, cap in 20 min.
    token = forge(_state["admin_id"], True, now - 100 * 60,
                  now + 5 * 60, now + 20 * 60, 15)
    r = c.post("/api/auth/refresh", headers=h(token))
    assert r.status_code == 200, r.text
    p = claims(r.json()["token"])
    assert p["auth_time"] == now - 100 * 60          # cap never moves
    assert p["abs_exp"] == now + 20 * 60
    assert p["exp"] <= p["abs_exp"]                  # idle clipped to cap
    assert p["exp"] > now + 5 * 60                   # idle did slide
    assert c.get("/api/admin/stats",
                 headers=h(r.json()["token"])).status_code == 200


def test_data_survives_expiry_and_returns_on_login():
    c = client()
    token = _state["user_token"]
    r = c.post("/api/profile", headers=h(token), json={
        "goal": "Web Developer", "level": "Beginner",
        "time_per_day": "2 hours", "duration": "8 weeks"})
    assert r.status_code == 200, r.text
    r = c.post("/api/chat/threads", headers=h(token))
    assert r.status_code == 200, r.text
    # Session expires: protected data is shut, not deleted.
    now = int(time.time())
    dead = forge(_state["user_id"], False, now - 13 * 3600, now - 60,
                 now - 3600, 120)
    assert c.get("/api/profile", headers=h(dead)).status_code == 401
    conn = db.connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM users WHERE id = ?",
                            (_state["user_id"],)).fetchone()[0] == 1
        assert conn.execute(
            "SELECT goal FROM profiles WHERE user_id = ?",
            (_state["user_id"],)).fetchone()[0] == "Web Developer"
        assert conn.execute(
            "SELECT COUNT(*) FROM chat_threads WHERE user_id = ?",
            (_state["user_id"],)).fetchone()[0] >= 1
    finally:
        conn.close()
    # Log in again: everything is back.
    r = c.post("/api/auth/login", json={
        "identifier": "alice1", "password": "alicepass"})
    assert r.status_code == 200, r.text
    fresh = r.json()["token"]
    assert c.get("/api/auth/me", headers=h(fresh)).status_code == 200
    profile = c.get("/api/profile", headers=h(fresh)).json()
    assert profile["goal"] == "Web Developer", profile
    threads = c.get("/api/chat/threads", headers=h(fresh)).json()
    assert len(threads) >= 1, threads


def test_admin_login_rejects_non_admin():
    c = client()
    # Regular user's correct password on the admin login: no token.
    r = c.post("/api/auth/login", json={
        "identifier": "alice1", "password": "alicepass",
        "admin_only": True})
    assert r.status_code == 403, r.text
    assert "token" not in r.json()
    # The same credentials still work on the user login.
    r = c.post("/api/auth/login", json={
        "identifier": "alice1", "password": "alicepass"})
    assert r.status_code == 200, r.text
    # And the admin still signs in through the admin login.
    r = c.post("/api/auth/login", json={
        "identifier": "Admin", "password": "AdminPass123!",
        "admin_only": True})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["is_admin"] is True


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all session-expiry tests passed")
