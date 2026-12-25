"""Security + validation tests (Muhammad's full-testing order, 2026-12-25).

Covers: SQL injection on user/admin login, wrong-password lockout
(3/2/1 tries left, 4th locks 1 hour, correct password also blocked,
X-Forwarded-For rotation must not bypass it), unauthorized admin API
access, XSS-shaped input storage/display, secrets never leaking in API
responses, and validation (empty/bad email/short password/10k+ inputs/
wrong types/bad admin settings) returning clean 4xx — never a 500.

Runs against a throwaway temp DB; the real backend/hunar.db is untouched.
Run: python -m pytest backend/tests/test_security_validation.py -q
or plain: python backend/tests/test_security_validation.py
"""
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
# Test-only credentials, set BEFORE the app imports (load_dotenv in
# app.main never overrides values already in the environment).
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-security-tests"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-sec-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")  # never the real hunar.db

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.routers import tasks as _tasks_router  # noqa: E402

_tasks_router.UPLOAD_DIR = os.path.join(_TMP, "uploads")

_client = None
_tokens = {}


def client():
    global _client
    if _client is None:
        _client = TestClient(app, raise_server_exceptions=False)
        _client.__enter__()  # startup: init_db + seed admin on the temp DB
        r = _client.post("/api/auth/register", json={
            "name": "Alice", "username": "alice1",
            "email": "alice@example.com", "password": "alicepass"})
        assert r.status_code == 200, r.text
        _tokens["user"] = r.json()["token"]
        _tokens["user_id"] = r.json()["user"]["id"]
        r = _client.post("/api/auth/login", json={
            "identifier": "Admin", "password": "AdminPass123!"})
        assert r.status_code == 200, r.text
        _tokens["admin"] = r.json()["token"]
    return _client


def user_h():
    client()
    return {"Authorization": f"Bearer {_tokens['user']}"}


def admin_h():
    client()
    return {"Authorization": f"Bearer {_tokens['admin']}"}


def register(username, password="password123"):
    r = client().post("/api/auth/register", json={
        "name": username.title(), "username": username,
        "email": f"{username}@example.com", "password": password})
    assert r.status_code == 200, r.text
    return r.json()


# ---- 1. SQL injection -----------------------------------------------------

SQLI = ["' OR '1'='1", "' OR 1=1 --", "admin'--",
        "' UNION SELECT * FROM users --", "\" OR \"\"=\""]


def test_sql_injection_login_never_succeeds():
    c = client()
    # Sacrificial accounts: failed tries count toward their lockout,
    # which is fine — they must simply never produce a token.
    register("sqliuser")
    r = c.post("/api/admin/users", headers=admin_h(), json={
        "name": "Sqli Admin", "username": "sqliadmin",
        "email": "sqliadmin@example.com", "password": "password123",
        "is_admin": True})
    assert r.status_code == 200, r.text
    for payload in SQLI:
        for ident, pw in ((payload, "whatever"), ("sqliuser", payload),
                          ("sqliadmin", payload)):
            r = c.post("/api/auth/login",
                       json={"identifier": ident, "password": pw})
            assert r.status_code in (401, 429), (ident, r.status_code, r.text)
            assert "token" not in r.json()


# ---- 2. Lockout -----------------------------------------------------------

def test_lockout_tries_left_then_one_hour_lock():
    c = client()
    register("lockme", "lockmepass")
    for expected_left in (3, 2, 1):
        r = c.post("/api/auth/login",
                   json={"identifier": "lockme", "password": "wrong"})
        assert r.status_code == 401, r.text
        assert f"{expected_left} tr" in r.json()["detail"], r.text
    r = c.post("/api/auth/login",
               json={"identifier": "lockme", "password": "wrong"})
    assert r.status_code == 429, r.text
    assert "60 minutes" in r.json()["detail"], r.text
    # Correct password is also blocked while locked.
    r = c.post("/api/auth/login",
               json={"identifier": "lockme", "password": "lockmepass"})
    assert r.status_code == 429, r.text


def test_lockout_x_forwarded_for_rotation_does_not_bypass():
    c = client()
    register("xffuser", "xffpass123")
    codes = []
    for i in range(4):
        r = c.post("/api/auth/login",
                   json={"identifier": "xffuser", "password": "wrong"},
                   headers={"X-Forwarded-For": f"192.168.1.{i}"})
        codes.append(r.status_code)
    assert codes == [401, 401, 401, 429], codes
    r = c.post("/api/auth/login",
               json={"identifier": "xffuser", "password": "xffpass123"},
               headers={"X-Forwarded-For": "192.168.1.99"})
    assert r.status_code == 429, r.text


def test_successful_login_resets_counter():
    c = client()
    register("resetuser", "resetpass1")
    for _ in range(2):
        assert c.post("/api/auth/login", json={
            "identifier": "resetuser", "password": "wrong"}).status_code == 401
    assert c.post("/api/auth/login", json={
        "identifier": "resetuser", "password": "resetpass1"}).status_code == 200
    r = c.post("/api/auth/login",
               json={"identifier": "resetuser", "password": "wrong"})
    assert r.status_code == 401 and "3 tries left" in r.json()["detail"]


# ---- 3. Unauthorized admin access -----------------------------------------

ADMIN_GETS = ["/api/admin/stats", "/api/admin/users", "/api/admin/users/1",
              "/api/admin/roadmaps", "/api/admin/providers",
              "/api/admin/models", "/api/admin/reports",
              "/api/admin/activity", "/api/admin/integrations",
              "/api/admin/site-settings"]
ADMIN_WRITES = [
    ("POST", "/api/admin/users",
     {"name": "X", "username": "x1x", "email": "x@x.com", "password": "xxxx"}),
    ("PATCH", "/api/admin/users/2", {"is_admin": True}),
    ("DELETE", "/api/admin/users/2", None),
    ("POST", "/api/admin/roadmaps", {"title": "X"}),
    ("PUT", "/api/admin/site-settings", {"registration_open": False}),
    ("PUT", "/api/admin/integrations", {"smtp_host": "evil"}),
    ("POST", "/api/admin/providers/groq/key", {"api_key": "evil"}),
    ("POST", "/api/admin/change-password",
     {"current_password": "x", "new_password": "yyyy"}),
    ("POST", "/api/admin/models",
     {"provider": "custom", "model": "m",
      "base_url": "https://x.example", "api_key": "k"}),
]


def test_admin_endpoints_require_admin_token():
    c = client()
    for path in ADMIN_GETS:
        assert c.get(path).status_code == 401, path
        assert c.get(path, headers=user_h()).status_code == 403, path
        assert c.get(path, headers={
            "Authorization": "Bearer garbage.token.here"}).status_code == 401
    for method, path, body in ADMIN_WRITES:
        assert c.request(method, path, json=body).status_code == 401, path
        assert c.request(method, path, json=body,
                         headers=user_h()).status_code == 403, path


def test_malformed_token_subject_is_401_not_500():
    import jwt as pyjwt
    c = client()
    for payload in ({"sub": "not-a-number"}, {},
                    {"sub": "99999999999999999999999"}, {"sub": "-1"}):
        token = pyjwt.encode(payload, os.environ["JWT_SECRET"],
                             algorithm="HS256")
        r = c.get("/api/auth/me",
                  headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401, (payload, r.status_code)
    # Token forged with the old published default secret.
    token = pyjwt.encode({"sub": "1", "is_admin": True},
                         "change-me-dev-only", algorithm="HS256")
    r = c.get("/api/admin/stats",
              headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401, r.text


def test_no_jwt_secret_env_means_no_forgeable_default():
    """With JWT_SECRET unset the app must use a random per-process
    secret, so a token signed with the old default is rejected while
    the real admin login still works."""
    code = (
        "import os, tempfile, sys\n"
        "sys.path.insert(0, os.path.join(os.getcwd()))\n"
        "import app.db as db\n"
        "db.DB_PATH = os.path.join(tempfile.mkdtemp(), 't.db')\n"
        "from app.main import app\n"
        "from fastapi.testclient import TestClient\n"
        "import jwt as pyjwt\n"
        "with TestClient(app, raise_server_exceptions=False) as c:\n"
        "    forged = pyjwt.encode({'sub': '1', 'is_admin': True},"
        " 'change-me-dev-only', algorithm='HS256')\n"
        "    r = c.get('/api/admin/stats',"
        " headers={'Authorization': f'Bearer {forged}'})\n"
        "    print('forged', r.status_code)\n"
        "    r = c.post('/api/auth/login', json={'identifier': 'Admin',"
        " 'password': 'AdminPass123!'})\n"
        "    print('login', r.status_code)\n"
    )
    env = dict(os.environ, JWT_SECRET="")
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        cwd=os.path.join(os.path.dirname(__file__), ".."), env=env,
        timeout=120)
    assert "forged 401" in out.stdout, out.stdout + out.stderr
    assert "login 200" in out.stdout, out.stdout + out.stderr


# ---- 4. XSS-shaped input ---------------------------------------------------

def test_xss_input_stored_as_plain_json_text():
    c = client()
    payload = "<script>alert(1)</script>"
    r = c.post("/api/auth/register", json={
        "name": payload, "username": "xssuser",
        "email": "xss@example.com", "password": "xsspass123"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    r = c.post("/api/profile", headers=h, json={
        "name": "<img src=x onerror=alert(1)>", "goal": payload,
        "level": "Beginner", "skills": ["<svg onload=alert(3)>"]})
    assert r.status_code == 200, r.text
    # Served as JSON (never text/html) with a script-blocking CSP; the
    # React frontend renders these as text (no dangerouslySetInnerHTML).
    for resp in (c.get("/api/profile", headers=h),
                 c.get("/api/auth/me", headers=h)):
        assert resp.headers["content-type"].startswith("application/json")
        assert "script-src 'self'" in resp.headers["content-security-policy"]
        assert resp.headers["x-content-type-options"] == "nosniff"
    # Chat thread title + a stored chat message round-trip as JSON text.
    tid = c.post("/api/chat/threads", headers=h).json()["id"]
    r = c.patch(f"/api/chat/threads/{tid}", headers=h,
                json={"title": payload})
    assert r.status_code == 200 and r.json()["title"] == payload
    conn = db.connect()
    try:
        db.add_message(conn, tid, "user", payload)
    finally:
        conn.close()
    r = c.get(f"/api/chat/threads/{tid}", headers=h)
    assert r.status_code == 200
    assert payload in [m["content"] for m in r.json()["messages"]]
    # Overflow thread id is a clean 404, not a 500.
    r = c.get("/api/chat/threads/99999999999999999999", headers=h)
    assert r.status_code == 404, r.text


# ---- 5. Secrets never leak -------------------------------------------------

def test_secrets_never_in_api_responses():
    c = client()
    fake = "sk-FAKESECRETKEY1234567890"
    assert c.post("/api/admin/providers/groq/key", headers=admin_h(),
                  json={"api_key": fake}).status_code == 200
    assert c.post("/api/admin/models", headers=admin_h(), json={
        "provider": "custom", "model": "m1",
        "base_url": "https://api.example.com/v1", "api_key": fake + "C",
        "display_name": "FakeModel"}).status_code == 200
    assert c.put("/api/admin/integrations", headers=admin_h(), json={
        "smtp_host": "smtp.example.com", "smtp_user": "u@example.com",
        "smtp_password": fake + "S", "tavily_api_key": fake + "T",
        "google_client_id": "fake-client-id"}).status_code == 200
    responses = [
        c.get("/api/admin/providers", headers=admin_h()),
        c.get("/api/admin/models", headers=admin_h()),
        c.get("/api/admin/integrations", headers=admin_h()),
        c.get("/api/admin/site-settings", headers=admin_h()),
        c.get("/api/admin/users", headers=admin_h()),
        c.get("/api/admin/users/1", headers=admin_h()),
        c.get("/api/admin/stats", headers=admin_h()),
        c.get("/api/auth/config"),
        c.get("/api/chat/models", headers=user_h()),
        c.get("/api/auth/me", headers=user_h()),
        # A key smuggled into the query string is ignored, never echoed.
        c.get(f"/api/admin/models/fetch?provider=unknown&api_key={fake}",
              headers=admin_h()),
    ]
    for resp in responses:
        assert resp.status_code == 200, resp.text
        for needle in (fake, "pbkdf2", "password_hash",
                       "api_key_encrypted", os.environ["FERNET_KEY"],
                       os.environ["JWT_SECRET"]):
            assert needle not in resp.text, (needle[:12], resp.text[:200])


# ---- 6. Validation ----------------------------------------------------------

def test_validation_bad_inputs_are_clean_4xx():
    c = client()
    ah, uh = admin_h(), user_h()
    cases = [
        # register / login / auth
        ("POST", "/api/auth/register", {"name": "  ", "username": "emptyname1", "email": "en@example.com", "password": "password1"}, None, 400),
        ("POST", "/api/auth/register", {"name": "E", "username": "bademail1", "email": "not-an-email", "password": "password1"}, None, 422),
        ("POST", "/api/auth/register", {"name": "E", "username": "shortpw1", "email": "sp@example.com", "password": "abc"}, None, 400),
        ("POST", "/api/auth/register", {"name": "A" * 10000, "username": "longname1", "email": "ln@example.com", "password": "password1"}, None, 422),
        ("POST", "/api/auth/register", {"name": "E", "username": "longpw1", "email": "lp@example.com", "password": "p" * 10000}, None, 422),
        ("POST", "/api/auth/register", {"name": 123, "username": True, "email": 5, "password": ["x"]}, None, 422),
        ("POST", "/api/auth/register", {"name": "E"}, None, 422),
        ("POST", "/api/auth/register", {"name": None, "username": None, "email": None, "password": None}, None, 422),
        ("POST", "/api/auth/login", {"identifier": "", "password": ""}, None, 400),
        ("POST", "/api/auth/login", {"identifier": "alice1"}, None, 422),
        ("POST", "/api/auth/login", {"identifier": 123, "password": 456}, None, 422),
        ("POST", "/api/auth/login", {"identifier": "a" * 10000, "password": "x"}, None, 422),
        ("POST", "/api/auth/forgot-password", {"email": "nope"}, None, 422),
        ("POST", "/api/auth/reset-password", {"email": "a@b.com", "code": 123456, "new_password": "password1"}, None, 422),
        ("POST", "/api/auth/reset-password", {"email": "alice@example.com", "code": "0" * 10000, "new_password": "password1"}, None, 422),
        ("POST", "/api/auth/google", {"credential": 123}, None, 422),
        # profile / tasks / roadmap generate
        ("POST", "/api/profile", {"goal": 123, "skills": "python"}, uh, 422),
        ("POST", "/api/profile", {"goal": "g" * 10000}, uh, 422),
        ("POST", "/api/profile", {"skills": ["s" * 1000] * 500}, uh, 422),
        ("POST", "/api/tasks/1/toggle", {"kind": "assignment"}, uh, 400),
        ("POST", "/api/tasks/-5/done", None, uh, 400),
        ("POST", "/api/tasks/999999/done", None, uh, 400),
        ("POST", "/api/tasks/99999999999999999999/done", None, uh, 400),
        ("POST", "/api/tasks/1/submit", {"link": {"a": 1}, "text": ["x"]}, uh, 400),
        ("POST", "/api/tasks/1/submit", {"link": 123, "text": 456}, uh, 400),
        ("POST", "/api/tasks/1/submit", {"link": "https://example.com", "text": "t" * 50000}, uh, 400),
        ("POST", "/api/tasks/-3/submit", {"link": "https://example.com", "text": "hi"}, uh, 400),
        ("POST", "/api/roadmap/generate", {"goal": 123, "duration": True}, uh, 422),
        ("POST", "/api/chat", {"message": "   "}, uh, 400),
        ("POST", "/api/chat", {"message": 123}, uh, 422),
        # admin users
        ("POST", "/api/admin/users", {"name": "X", "username": "badmail1", "email": "x@.", "password": "password1"}, ah, 400),
        ("POST", "/api/admin/users", {"name": "  ", "username": "emptyname2", "email": "en2@example.com", "password": "password1"}, ah, 400),
        ("POST", "/api/admin/users", {"name": "A" * 10000, "username": "longname2", "email": "ln2@example.com", "password": "password1"}, ah, 422),
        ("PATCH", "/api/admin/users/2", {"email": "notemail"}, ah, 400),
        ("PATCH", "/api/admin/users/2", {"name": ""}, ah, 400),
        ("PATCH", "/api/admin/users/2", {"name": "B" * 10000}, ah, 422),
        ("GET", "/api/admin/users/99999999999999999999", None, ah, 404),
        ("GET", "/api/admin/users/abc", None, ah, 422),
        # admin roadmaps
        ("POST", "/api/admin/roadmaps", {"title": ""}, ah, 400),
        ("POST", "/api/admin/roadmaps", {"title": "BadMonths", "months": ["x"]}, ah, 400),
        ("POST", "/api/admin/roadmaps", {"title": "BadData", "data": {"months": "x"}}, ah, 400),
        ("POST", "/api/admin/roadmaps", {"title": "BadWeeks", "data": {"months": [{"weeks": "x"}]}}, ah, 400),
        ("POST", "/api/admin/roadmaps", {"title": "T" * 10000}, ah, 422),
        ("GET", "/api/admin/reports?date=not-a-date", None, ah, 400),
        ("GET", "/api/admin/reports?date=2026-13-45", None, ah, 400),
        # admin settings / integrations / providers
        ("PUT", "/api/admin/site-settings", {"registration_open": "maybe"}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"min_password_length": "abc"}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"login_max_tries": -5}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"login_lockout_minutes": 999999}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"default_theme": "purple"}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"site_name": {"x": 1}}, ah, 400),
        ("PUT", "/api/admin/site-settings", {"announcement_text": "a" * 10000}, ah, 400),
        ("PUT", "/api/admin/site-settings", ["x"], ah, 422),
        ("PUT", "/api/admin/integrations", {"smtp_port": 587}, ah, 422),
        ("PUT", "/api/admin/integrations", {"smtp_port": "not-a-port"}, ah, 400),
        ("PUT", "/api/admin/integrations", {"smtp_port": "99999999"}, ah, 400),
        ("PUT", "/api/admin/integrations", {"smtp_host": "h" * 10000}, ah, 422),
        ("POST", "/api/admin/providers/groq/key", {"api_key": "   "}, ah, 400),
        ("POST", "/api/admin/providers/groq/model", {"model": ""}, ah, 400),
        ("POST", "/api/admin/providers/groq/model", {"model": "m" * 10000}, ah, 422),
        ("POST", "/api/admin/models", {"provider": "custom", "model": "m", "base_url": "javascript:alert(1)", "api_key": "k"}, ah, 400),
        ("POST", "/api/admin/models", {"provider": "custom", "model": "m", "base_url": "http://", "api_key": "k"}, ah, 400),
        ("POST", "/api/admin/models", {"provider": "custom", "model": "m" * 10000, "base_url": "https://x.example", "api_key": "k"}, ah, 422),
        ("POST", "/api/admin/change-password", {"current_password": "AdminPass123!", "new_password": "abc"}, ah, 400),
    ]
    for method, path, body, headers, expected in cases:
        r = c.request(method, path, json=body, headers=headers)
        assert r.status_code == expected, (method, path, r.status_code, r.text[:200])
    # Malformed JSON bodies.
    r = c.post("/api/auth/login", content=b"{not json",
               headers={"Content-Type": "application/json"})
    assert r.status_code == 422, r.text
    r = c.post("/api/tasks/1/submit", content=b"{not json",
               headers={**uh, "Content-Type": "application/json"})
    assert r.status_code == 400, r.text
    # The bad settings saves above changed nothing.
    site = c.get("/api/admin/site-settings", headers=ah).json()
    assert site["registration_open"] is True
    assert site["site_name"] == "Hunar"


def test_valid_flows_still_work():
    c = client()
    ah, uh = admin_h(), user_h()
    # Valid site settings + integrations save.
    r = c.put("/api/admin/site-settings", headers=ah, json={
        "announcement_text": "Welcome", "min_password_length": 6,
        "registration_open": True})
    assert r.status_code == 200 and r.json()["announcement_text"] == "Welcome"
    r = c.put("/api/admin/site-settings", headers=ah,
              json={"announcement_text": "", "min_password_length": 4})
    assert r.status_code == 200
    r = c.put("/api/admin/integrations", headers=ah,
              json={"smtp_port": "587", "smtp_host": "smtp.example.com"})
    assert r.status_code == 200 and r.json()["smtp_port"] == "587"
    # Valid profile, task submit (JSON + small file), roadmap CRUD.
    r = c.post("/api/profile", headers=uh, json={
        "goal": "Web Developer", "level": "Beginner",
        "skills": ["HTML"], "time_per_day": "2 hours",
        "duration": "2 months"})
    assert r.status_code == 200 and r.json()["complete"] is True
    # Submission belongs to a real roadmap day: generate one first.
    r = c.post("/api/roadmap/generate", headers=uh,
               json={"goal": "Web Developer", "duration": "2 months"})
    assert r.status_code == 200, r.text
    r = c.post("/api/tasks/1/submit", headers=uh,
               json={"link": "https://example.com", "text": "done"})
    assert r.status_code == 200, r.text
    r = c.post("/api/tasks/1/submit", headers=uh,
               data={"link": "https://example.com", "text": "with file"},
               files={"file": ("work.txt", b"hello", "text/plain")})
    assert r.status_code == 200, r.text
    r = c.post("/api/tasks/1/submit", headers=uh,
               files={"file": ("big.bin", b"x" * (10 * 1024 * 1024 + 1),
                               "application/octet-stream")})
    assert r.status_code == 400, r.text[:200]
    r = c.post("/api/admin/roadmaps", headers=ah, json={
        "title": "Valid Roadmap", "months": [
            {"weeks": [{"days": [{"title": "Day 1"}]}]}]})
    assert r.status_code == 200, r.text
    slug = r.json()["slug"]
    r = c.put(f"/api/admin/roadmaps/{slug}", headers=ah,
              json={"title": "Valid Roadmap 2"})
    assert r.status_code == 200, r.text
    r = c.put(f"/api/admin/roadmaps/{slug}", headers=ah,
              json={"months": ["x"]})
    assert r.status_code == 400, r.text
    assert c.delete(f"/api/admin/roadmaps/{slug}",
                    headers=ah).status_code == 200


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all security/validation tests passed")
