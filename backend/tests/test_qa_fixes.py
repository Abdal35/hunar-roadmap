"""QA-fix tests (2026-12-25 A-to-Z audit): current_day advances,
forgot-password cooldown, last-admin patch guard, submission
validation, provider failover, HF model without key.
Temp DB only. Run: python backend/tests/test_qa_fixes.py
"""
import asyncio
import os
import sys
import tempfile

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-qa-tests-32chars"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-qa-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.routers import tasks as _tasks  # noqa: E402

_tasks.UPLOAD_DIR = os.path.join(_TMP, "uploads")
_c = None
_tok = {}


def client():
    global _c
    if _c is None:
        _c = TestClient(app, raise_server_exceptions=False)
        _c.__enter__()
        r = _c.post("/api/auth/register", json={
            "name": "Bob", "username": "bob1",
            "email": "bob@example.com", "password": "bobpass123"})
        assert r.status_code == 200, r.text
        _tok["user"] = r.json()["token"]
        r = _c.post("/api/auth/login", json={
            "identifier": "Admin", "password": "AdminPass123!"})
        assert r.status_code == 200, r.text
        _tok["admin"] = r.json()["token"]
        _tok["admin_id"] = r.json()["user"]["id"]
    return _c


def uh():
    client()
    return {"Authorization": f"Bearer {_tok['user']}"}


def ah():
    client()
    return {"Authorization": f"Bearer {_tok['admin']}"}


def test_current_day_advances_and_submission_validation():
    c = client()
    r = c.post("/api/profile", headers=uh(), json={
        "goal": "Web Developer", "level": "Beginner", "skills": [],
        "time_per_day": "2 hours", "duration": "2 months"})
    assert r.status_code == 200, r.text
    r = c.post("/api/roadmap/generate", headers=uh(),
               json={"goal": "Web Developer", "duration": "2 months"})
    assert r.status_code == 200, r.text
    today = c.get("/api/tasks/today", headers=uh()).json()
    assert today["day"] == 1, today
    # Empty / exe / out-of-roadmap submissions are rejected.
    assert c.post("/api/tasks/1/submit", headers=uh(),
                  json={}).status_code == 400
    assert c.post("/api/tasks/999/submit", headers=uh(),
                  json={"link": "https://example.com"}).status_code == 400
    assert c.post("/api/tasks/1/submit", headers=uh(),
                  files={"file": ("evil.exe", b"x",
                                  "application/octet-stream")}).status_code == 400
    assert c.post("/api/tasks/999/done", headers=uh()).status_code == 400
    # Completing Day 1 moves today to Day 2.
    r = c.post("/api/tasks/1/done", headers=uh())
    assert r.status_code == 200, r.text
    today = c.get("/api/tasks/today", headers=uh()).json()
    assert today["day"] == 2, today
    prog = c.get("/api/progress", headers=uh()).json()
    assert prog["current_day"] == 2 and prog["percent"] <= 100, prog


def test_last_admin_patch_guard():
    c = client()
    r = c.patch(f"/api/admin/users/{_tok['admin_id']}", headers=ah(),
                json={"is_admin": False})
    assert r.status_code == 400, r.text
    r = c.patch(f"/api/admin/users/{_tok['admin_id']}", headers=ah(),
                json={"is_active": False})
    assert r.status_code == 400, r.text


def test_hf_model_without_key():
    c = client()
    r = c.post("/api/admin/models", headers=ah(), json={
        "provider": "custom", "model": "hunar",
        "base_url": "https://example-hunar-model.hf.space",
        "display_name": "Hunar HF Test"})
    assert r.status_code == 200, r.text
    slug = r.json()["id"].split(":", 1)[-1] if ":" in r.json()["id"] else r.json().get("slug")
    models = c.get("/api/chat/models", headers=uh()).json()["models"]
    assert any(m["label"] == "Hunar HF Test" for m in models), models
    r = c.post(f"/api/admin/models/{slug}/activate", headers=ah())
    assert r.status_code == 200, r.text


def test_forgot_password_cooldown():
    # Email not configured in test env -> 503 before cooldown logic;
    # configure fake SMTP settings so the flow reaches the code path,
    # then the send itself will fail (502) but the request is recorded
    # and an immediate second request must NOT send/reset again.
    c = client()
    r = c.put("/api/admin/integrations", headers=ah(), json={
        "smtp_host": "127.0.0.1", "smtp_port": "9",
        "smtp_user": "bob@example.com", "smtp_password": "x"})
    assert r.status_code == 200, r.text
    r1 = c.post("/api/auth/forgot-password",
                json={"email": "bob@example.com"})
    assert r1.status_code in (200, 502), r1.text
    r2 = c.post("/api/auth/forgot-password",
                json={"email": "bob@example.com"})
    # Cooldown: same ok reply, no second send attempt (would be 502).
    assert r2.status_code == 200, r2.text


def test_provider_failover():
    from app import llm, providers as prov
    from app.db import connect
    conn = connect()
    try:
        # Two configured built-ins with fake keys; active = groq.
        prov.set_provider_key(conn, "groq", "fake-groq-key")
        prov.set_provider_key(conn, "gemini", "fake-gemini-key")
        prov.set_active_provider_id(conn, "groq")
        conn.commit()
        calls = []

        async def fake_call(resolved, messages, timeout):
            calls.append(resolved["provider_id"])
            if resolved["provider_id"] == "groq":
                raise llm.LLMError("Groq rate limited (HTTP 429)")
            return "fallback reply", 5

        orig = llm._call_resolved
        llm._call_resolved = fake_call
        try:
            text, _lat, pid, _model = asyncio.run(
                llm.llm_chat(conn, [{"role": "user", "content": "hi"}]))
        finally:
            llm._call_resolved = orig
        assert text == "fallback reply" and pid == "gemini", (text, pid)
        assert calls[0] == "groq" and "gemini" in calls, calls
    finally:
        conn.close()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all QA-fix tests passed")
