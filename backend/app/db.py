"""SQLite helpers for hunar-roadmap."""
import json
import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "hunar.db")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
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
                current_day INTEGER NOT NULL DEFAULT 2,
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
            INSERT OR IGNORE INTO settings (key, value) VALUES ('active_provider', 'groq');
            INSERT OR IGNORE INTO providers (slug, name, active_model) VALUES
                ('groq', 'Groq', 'openai/gpt-oss-120b'),
                ('gemini', 'Gemini', 'gemini-3.5-flash-lite'),
                ('claude', 'Claude', 'claude-sonnet-4-5');
            """
        )
        conn.commit()
    finally:
        conn.close()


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
