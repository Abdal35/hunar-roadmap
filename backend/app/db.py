"""Database helpers for hunar-roadmap.

Default is a local SQLite file (laptop / Codespace). When DATABASE_URL is
set to a Postgres URL (e.g. a free Neon/Supabase database) the same code
runs on Postgres instead, so users/roadmaps/settings survive restarts and
redeploys on hosts with an ephemeral disk (Render free). The SQL in this
codebase is written in the common subset; the small wrapper below
translates the few SQLite-isms (``?`` placeholders, INSERT OR IGNORE,
``cur.lastrowid``) for Postgres.
"""
import json
import os
import re
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "hunar.db")
DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip()
USE_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def connect():
    if USE_POSTGRES:
        return _PgConnection(DATABASE_URL)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


# ---- Postgres adapter (same surface the code uses on sqlite3) ------------

class _PgRow(dict):
    """dict row that also supports row[0] like sqlite3.Row."""

    def __init__(self, keys, values):
        super().__init__(zip(keys, values))
        self._values = list(values)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


class _PgCursor:
    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid
        self.rowcount = cur.rowcount

    def _rows(self, raw):
        keys = [d.name for d in self._cur.description] if self._cur.description else []
        return [_PgRow(keys, r) for r in raw]

    def fetchone(self):
        raw = self._cur.fetchone()
        if raw is None:
            return None
        return self._rows([raw])[0]

    def fetchall(self):
        return self._rows(self._cur.fetchall())

    def __iter__(self):
        return iter(self.fetchall())


_ID_TABLES = ("users", "chat_threads", "chat_messages", "submissions")


def _pg_sql(sql: str) -> str:
    sql = sql.replace("?", "%s")
    if re.search(r"INSERT\s+OR\s+IGNORE\s+INTO", sql, re.I):
        sql = re.sub(r"INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", sql, flags=re.I)
        sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    return sql


class _PgConnection:
    def __init__(self, url):
        import psycopg

        self._conn = psycopg.connect(url, connect_timeout=15)

    def execute(self, sql, params=()):
        sql_pg = _pg_sql(sql)
        cur = self._conn.cursor()
        m = re.match(r"\s*INSERT\s+INTO\s+(\w+)", sql_pg, re.I)
        want_id = bool(m) and m.group(1).lower() in _ID_TABLES \
            and "ON CONFLICT" not in sql_pg.upper()
        if want_id:
            sql_pg = sql_pg.rstrip().rstrip(";") + " RETURNING id"
        cur.execute(sql_pg, tuple(params) if params else None)
        lastrowid = None
        if want_id:
            row = cur.fetchone()
            lastrowid = row[0] if row else None
        return _PgCursor(cur, lastrowid)

    def executescript(self, script):
        script = script.replace("INTEGER PRIMARY KEY AUTOINCREMENT",
                                "SERIAL PRIMARY KEY")
        for stmt in script.split(";"):
            if stmt.strip():
                self.execute(stmt)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                username TEXT UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'free',
                is_admin INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS profiles (
                user_id INTEGER PRIMARY KEY,
                name TEXT,
                goal TEXT,
                level TEXT,
                skills TEXT,
                time_per_day TEXT,
                duration TEXT,
                learning_style TEXT,
                language TEXT,
                interests TEXT,
                experience TEXT,
                summary TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS chat_state (
                user_id INTEGER PRIMARY KEY,
                stage TEXT NOT NULL DEFAULT 'greeting',
                asked TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS chat_threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL DEFAULT 'New chat',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id INTEGER NOT NULL REFERENCES chat_threads(id) ON DELETE CASCADE,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                meta TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_chat_threads_user
                ON chat_threads(user_id, updated_at DESC, id DESC);
            CREATE INDEX IF NOT EXISTS idx_chat_messages_thread
                ON chat_messages(thread_id, id);
            CREATE TABLE IF NOT EXISTS roadmaps (
                slug TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                goal TEXT,
                level TEXT,
                duration TEXT,
                total_days INTEGER NOT NULL DEFAULT 56,
                description TEXT,
                data TEXT NOT NULL,
                is_library INTEGER NOT NULL DEFAULT 0,
                times_used INTEGER NOT NULL DEFAULT 0,
                created_by TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS user_roadmaps (
                user_id INTEGER PRIMARY KEY,
                roadmap_slug TEXT,
                current_day INTEGER NOT NULL DEFAULT 1,
                started_at TEXT
            );
            CREATE TABLE IF NOT EXISTS tasks (
                user_id INTEGER NOT NULL,
                day INTEGER NOT NULL,
                kind TEXT NOT NULL,
                title TEXT,
                done INTEGER NOT NULL DEFAULT 0,
                submitted_at TEXT,
                submission_link TEXT,
                submission_text TEXT,
                PRIMARY KEY (user_id, day, kind)
            );
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                day INTEGER NOT NULL,
                link TEXT,
                text TEXT,
                filename TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS progress (
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                minutes INTEGER NOT NULL DEFAULT 0,
                days_done TEXT NOT NULL DEFAULT '[]',
                PRIMARY KEY (user_id, date)
            );
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                kind TEXT NOT NULL,
                detail TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS login_attempts (
                identifier TEXT NOT NULL,
                ip TEXT NOT NULL,
                failed_count INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                last_attempt TEXT,
                PRIMARY KEY (identifier, ip)
            );
            CREATE TABLE IF NOT EXISTS password_resets (
                email TEXT PRIMARY KEY,
                code_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS password_reset_requests (
                email TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS providers (
                slug TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                api_key_encrypted TEXT NOT NULL DEFAULT '',
                active_model TEXT NOT NULL DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'unknown',
                last_error TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS custom_models (
                slug TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                display_name TEXT NOT NULL,
                base_url TEXT NOT NULL,
                api_key_encrypted TEXT NOT NULL DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'unknown',
                last_error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS search_cache (
                topic TEXT PRIMARY KEY,
                links_json TEXT NOT NULL DEFAULT '[]',
                video_json TEXT NOT NULL DEFAULT 'null',
                fetched_at TEXT NOT NULL
            );
            INSERT OR IGNORE INTO settings (key, value) VALUES ('active_provider', 'groq');
            INSERT OR IGNORE INTO providers (slug, name, active_model) VALUES
                ('groq', 'Groq', 'openai/gpt-oss-120b'),
                ('gemini', 'Gemini', 'gemini-3.5-flash-lite'),
                ('claude', 'Claude', 'claude-sonnet-4-5');
            """
        )
        if not USE_POSTGRES:
            _migrate_users(conn)
        _migrate_current_day(conn)
        conn.commit()
    finally:
        conn.close()


def _migrate_current_day(conn):
    """Roadmaps used to start on Day 2, so Day 1 looked finished by itself.
    Users who were put on Day 2 but have NO record of doing Day 1 or Day 2
    (no done task, no submission, no day in progress) go back to Day 1.
    Anyone who really did work on Day 1/2 keeps their current day."""
    for row in conn.execute(
            "SELECT user_id FROM user_roadmaps WHERE current_day = 2"):
        uid = row["user_id"]
        did_work = conn.execute(
            "SELECT 1 FROM tasks WHERE user_id = ? AND day IN (1, 2) AND done = 1",
            (uid,)).fetchone()
        if did_work:
            continue
        submitted = conn.execute(
            "SELECT 1 FROM submissions WHERE user_id = ? AND day IN (1, 2)",
            (uid,)).fetchone()
        if submitted:
            continue
        progressed = False
        for r in conn.execute(
                "SELECT days_done FROM progress WHERE user_id = ?", (uid,)):
            days = jloads(r["days_done"], [])
            if 1 in days or 2 in days:
                progressed = True
                break
        if progressed:
            continue
        conn.execute("UPDATE user_roadmaps SET current_day = 1 WHERE user_id = ?",
                     (uid,))


def _migrate_users(conn):
    """Add the username/plan columns to an existing users table and give
    every existing user a username derived from their email prefix
    (made unique when needed). New tables already have both columns."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
    if "username" not in cols:
        # SQLite cannot ADD a UNIQUE column; add it plain and index it.
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    if "plan" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN plan TEXT NOT NULL DEFAULT 'free'")
    # Backfill a username for users created before the column existed.
    taken = {r[0].lower() for r in
             conn.execute("SELECT username FROM users WHERE username IS NOT NULL")}
    for row in conn.execute(
            "SELECT id, email FROM users WHERE username IS NULL OR username = ''"):
        base = (row["email"].split("@")[0] or "user").strip().lower()
        base = "".join(c for c in base if c.isalnum() or c in ("_", ".", "-")) or "user"
        candidate = base
        n = 2
        while candidate.lower() in taken:
            candidate = f"{base}{n}"
            n += 1
        taken.add(candidate.lower())
        conn.execute("UPDATE users SET username = ? WHERE id = ?", (candidate, row["id"]))


# ---- generic row helpers -------------------------------------------------

def row_to_dict(row):
    return dict(row) if row is not None else None


def jloads(raw, default):
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


def jdumps(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def log_activity(conn, user_id, kind, detail=""):
    conn.execute(
        "INSERT INTO activity (user_id, kind, detail, created_at) VALUES (?, ?, ?, ?)",
        (user_id, kind, detail if isinstance(detail, str) else jdumps(detail), now_iso()),
    )


def get_profile_row(conn, user_id):
    return conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()


def profile_to_dict(row):
    if row is None:
        return None
    d = row_to_dict(row)
    d["skills"] = jloads(d.get("skills"), [])
    d["interests"] = jloads(d.get("interests"), [])
    d.pop("user_id", None)
    d.pop("updated_at", None)
    return d


def profile_is_complete(p):
    if not p:
        return False
    return bool(p.get("goal") and p.get("level") and p.get("time_per_day") and p.get("duration"))


def upsert_profile(conn, user_id, fields):
    existing = get_profile_row(conn, user_id)
    cols = ["name", "goal", "level", "skills", "time_per_day", "duration",
            "learning_style", "language", "interests", "experience", "summary"]
    data = {}
    if existing:
        for c in cols:
            data[c] = existing[c]
    else:
        data = {c: None for c in cols}
    for k, v in fields.items():
        if k in cols:
            if k in ("skills", "interests") and isinstance(v, list):
                data[k] = jdumps(v)
            else:
                data[k] = v
    if existing:
        conn.execute(
            """UPDATE profiles SET name=?, goal=?, level=?, skills=?, time_per_day=?,
               duration=?, learning_style=?, language=?, interests=?, experience=?,
               summary=?, updated_at=? WHERE user_id=?""",
            (data["name"], data["goal"], data["level"], data["skills"], data["time_per_day"],
             data["duration"], data["learning_style"], data["language"], data["interests"],
             data["experience"], data["summary"], now_iso(), user_id),
        )
    else:
        conn.execute(
            """INSERT INTO profiles (user_id, name, goal, level, skills, time_per_day,
               duration, learning_style, language, interests, experience, summary, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, data["name"], data["goal"], data["level"], data["skills"],
             data["time_per_day"], data["duration"], data["learning_style"],
             data["language"], data["interests"], data["experience"], data["summary"], now_iso()),
        )
    conn.commit()
    return profile_to_dict(get_profile_row(conn, user_id))


def roadmap_row_to_dict(row):
    if row is None:
        return None
    d = row_to_dict(row)
    data = jloads(d.pop("data"), {})
    out = {
        "slug": d["slug"],
        "title": d["title"],
        "goal": d.get("goal"),
        "level": d.get("level"),
        "duration": d.get("duration"),
        "total_days": d.get("total_days"),
        "description": d.get("description"),
        "template": bool(data.get("template", False)),
        # The saved requirement fingerprint (daily time, known skills,
        # learning style) is what exact reuse matches on — never drop
        # it on a re-save.
        "time_per_day": data.get("time_per_day"),
        "requirement": data.get("requirement"),
        "skills": data.get("skills"),
        "learning_style": data.get("learning_style"),
        "months": data.get("months", []),
        "is_library": bool(d.get("is_library")),
        "times_used": d.get("times_used", 0),
    }
    return out


def get_roadmap(conn, slug):
    row = conn.execute("SELECT * FROM roadmaps WHERE slug = ?", (slug,)).fetchone()
    return roadmap_row_to_dict(row)


def get_user_roadmap_slug(conn, user_id):
    row = conn.execute(
        "SELECT roadmap_slug, current_day FROM user_roadmaps WHERE user_id = ?", (user_id,)
    ).fetchone()
    return row_to_dict(row) if row else None


# ---- chat threads / messages (persistent chat history) --------------------

def thread_to_dict(row, message_count=None):
    d = row_to_dict(row)
    if message_count is not None:
        d["message_count"] = message_count
    return d


def list_threads(conn, user_id):
    rows = conn.execute(
        """SELECT t.*, (SELECT COUNT(*) FROM chat_messages m WHERE m.thread_id = t.id)
           AS message_count FROM chat_threads t WHERE t.user_id = ?
           ORDER BY t.updated_at DESC, t.id DESC""",
        (user_id,),
    ).fetchall()
    return [thread_to_dict(r, r["message_count"]) for r in rows]


def create_thread(conn, user_id, title="New chat"):
    # A user keeps at most one empty thread: drop older ones that never got
    # a message, so "Start a new chat" taps do not pile up blank entries.
    conn.execute(
        """DELETE FROM chat_threads WHERE user_id = ? AND id NOT IN
           (SELECT DISTINCT thread_id FROM chat_messages)""",
        (user_id,),
    )
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO chat_threads (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (user_id, title, now, now),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM chat_threads WHERE id = ?", (cur.lastrowid,)).fetchone()
    return thread_to_dict(row, 0)


def _valid_id(value) -> bool:
    """True for ids SQLite can bind (a huge path id used to 500)."""
    return isinstance(value, int) and 1 <= value <= 2**63 - 1


def get_thread(conn, user_id, thread_id):
    if not _valid_id(thread_id):
        return None
    row = conn.execute(
        "SELECT * FROM chat_threads WHERE id = ? AND user_id = ?", (thread_id, user_id)
    ).fetchone()
    return row_to_dict(row)


def get_thread_messages(conn, thread_id):
    if not _valid_id(thread_id):
        return []
    rows = conn.execute(
        "SELECT * FROM chat_messages WHERE thread_id = ? ORDER BY id",
        (thread_id,),
    ).fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["meta"] = jloads(d.get("meta"), {})
        out.append(d)
    return out


def title_from_message(text):
    t = " ".join((text or "").split())
    return t[:60] if t else "New chat"


def unique_thread_title(conn, user_id, base, exclude_id=None):
    """Make a thread title unique for this user: 'X', 'X (2)', 'X (3)', ...
    exclude_id skips one thread (so renaming a thread to its own current
    title keeps the title instead of becoming 'Title (2)')."""
    base = (base or "New chat").strip() or "New chat"
    title = base
    n = 2
    while conn.execute(
        "SELECT 1 FROM chat_threads WHERE user_id = ? AND title = ? AND id != ?",
        (user_id, title, exclude_id if exclude_id is not None else -1),
    ).fetchone():
        title = f"{base} ({n})"
        n += 1
    return title


def add_message(conn, thread_id, role, content, meta=None):
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO chat_messages (thread_id, role, content, meta, created_at) VALUES (?, ?, ?, ?, ?)",
        (thread_id, role, content, jdumps(meta or {}), now),
    )
    conn.execute("UPDATE chat_threads SET updated_at = ? WHERE id = ?", (now, thread_id))
    conn.commit()
    row = conn.execute("SELECT * FROM chat_messages WHERE id = ?", (cur.lastrowid,)).fetchone()
    d = row_to_dict(row)
    d["meta"] = jloads(d.get("meta"), {})
    return d


def rename_thread(conn, user_id, thread_id, title):
    """Rename a thread. The title is trimmed, capped at 60 chars and made
    unique per user (a duplicate becomes 'Title (2)'). Only the title
    changes — updated_at is left alone so renaming does not reorder history.
    Returns the updated thread dict, or None when the thread is not the
    user's."""
    if not _valid_id(thread_id):
        return None
    title = (title or "").strip()
    if not title:
        raise ValueError("Title must not be empty")
    title = unique_thread_title(conn, user_id, title[:60], exclude_id=thread_id)
    conn.execute("UPDATE chat_threads SET title = ? WHERE id = ? AND user_id = ?",
                 (title, thread_id, user_id))
    conn.commit()
    return get_thread(conn, user_id, thread_id)


def delete_thread(conn, user_id, thread_id):
    if not _valid_id(thread_id):
        return
    conn.execute("DELETE FROM chat_messages WHERE thread_id = ?", (thread_id,))
    conn.execute("DELETE FROM chat_threads WHERE id = ? AND user_id = ?", (thread_id, user_id))
    conn.commit()
