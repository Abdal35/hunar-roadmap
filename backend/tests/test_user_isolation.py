"""User isolation: one user must never access another's account data.

A token only ever sees its own profile, chat threads and roadmap.
No token at all (new device/browser) gets 401 everywhere private —
login is always asked first.
"""
import os
import sys
import tempfile

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-isolation-tests"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-isolation-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

_c = None
_s = {}


def client():
    global _c
    if _c is None:
        _c = TestClient(app, raise_server_exceptions=False)
        _c.__enter__()
        for name in ("alice", "bob"):
            r = _c.post("/api/auth/register", json={
                "name": name.title(), "username": name + "1",
                "email": f"{name}@example.com", "password": name + "pass1"})
            assert r.status_code == 200, r.text
            _s[name] = r.json()["token"]
        r = _c.post("/api/chat/threads", headers=h(_s["alice"]))
        assert r.status_code in (200, 201), r.text
        _s["alice_thread"] = r.json()["id"]
    return _c


def h(t):
    return {"Authorization": f"Bearer {t}"}


def test_new_device_no_token_asks_login():
    c = client()
    for path in ("/api/auth/me", "/api/profile", "/api/chat/threads",
                 "/api/roadmap", "/api/tasks/today", "/api/progress"):
        assert c.get(path).status_code == 401, path


def test_user_cannot_read_other_users_thread():
    c = client()
    r = c.get(f"/api/chat/threads/{_s['alice_thread']}", headers=h(_s["bob"]))
    assert r.status_code in (403, 404), r.text
    r = c.delete(f"/api/chat/threads/{_s['alice_thread']}", headers=h(_s["bob"]))
    assert r.status_code in (403, 404), r.text
    # Alice's thread still exists for Alice.
    r = c.get(f"/api/chat/threads/{_s['alice_thread']}", headers=h(_s["alice"]))
    assert r.status_code == 200, r.text


def test_profiles_are_separate():
    c = client()
    c.post("/api/profile", headers=h(_s["alice"]),
           json={"goal": "Web Developer", "level": "Beginner"})
    bob = c.get("/api/profile", headers=h(_s["bob"])).json()
    assert bob.get("goal") != "Web Developer", bob
    me = c.get("/api/auth/me", headers=h(_s["bob"])).json()
    assert (me.get("user") or me)["username"] == "bob1", me


def test_user_token_cannot_use_admin():
    c = client()
    assert c.get("/api/admin/users", headers=h(_s["alice"])).status_code == 403


if __name__ == "__main__":
    test_new_device_no_token_asks_login()
    test_user_cannot_read_other_users_thread()
    test_profiles_are_separate()
    test_user_token_cannot_use_admin()
    print("user isolation tests pass")
