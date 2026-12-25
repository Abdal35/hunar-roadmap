"""Admin panel API — custom (LangChain/LangSmith ship no user-facing panel).

All endpoints require a JWT with is_admin=true (else 403).
Never returns any API key value.
"""
import os
import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..auth import hash_password, require_admin
from ..crypto import encrypt_key
from ..db import (connect, get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps,
                  jloads, now_iso, profile_to_dict, roadmap_row_to_dict, row_to_dict,
                  today_str)
from ..groq import slugify
from ..llm import fetch_models_for, test_provider
from .. import providers as prov
from ..services import _done_days_all, compute_progress
from ..site_settings import get_site_settings, save_site_settings

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _user_name(conn, user_id):
    if not user_id:
        return None
    row = conn.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["name"] if row else None


def _activity_items(conn, rows):
    out = []
    for r in rows:
        out.append({"id": r["id"], "kind": r["kind"], "detail": r["detail"],
                    "user_id": r["user_id"], "user_name": _user_name(conn, r["user_id"]),
                    "created_at": r["created_at"]})
    return out


@router.get("/stats")
def stats(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        lib = conn.execute("SELECT COUNT(*) FROM roadmaps WHERE is_library = 1").fetchone()[0]
        generated = conn.execute("SELECT COALESCE(SUM(times_used), 0) FROM roadmaps").fetchone()[0]
        today = today_str()
        subs_today = conn.execute(
            "SELECT COUNT(*) FROM submissions WHERE substr(created_at, 1, 10) = ?",
            (today,)).fetchone()[0]
        week_ago = (date.today() - timedelta(days=7)).isoformat()
        active7 = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM progress WHERE date >= ?",
            (week_ago,)).fetchone()[0]
        recent = conn.execute(
            "SELECT * FROM activity ORDER BY id DESC LIMIT 10").fetchall()
        # today progress: users with a current roadmap vs those who finished today
        users_with_rm = conn.execute(
            "SELECT user_id, roadmap_slug, current_day FROM user_roadmaps").fetchall()
        total = len(users_with_rm)
        done = 0
        for u in users_with_rm:
            row = conn.execute(
                "SELECT days_done FROM progress WHERE user_id = ? AND date = ?",
                (u["user_id"], today)).fetchone()
            if row and u["current_day"] in jloads(row["days_done"], []):
                done += 1
        pct = round(done / total * 100) if total else 0
        # ---- dashboard charts/trends (all computed from real rows) ----
        today_d = date.today()
        def _cnt(sql, args=()):
            return conn.execute(sql, args).fetchone()[0] or 0
        def _trend(curr, prev, label):
            if prev:
                pctv = round((curr - prev) / prev * 100, 1)
                return {"pct": pctv, "label": label, "note": f"{curr} vs {prev}"}
            if curr:
                return {"pct": None, "label": label, "note": f"{curr} new"}
            return {"pct": 0, "label": label, "note": "no change"}
        d7 = (today_d - timedelta(days=6)).isoformat()
        d14 = (today_d - timedelta(days=13)).isoformat()
        d7_end = (today_d - timedelta(days=7)).isoformat()
        yday = (today_d - timedelta(days=1)).isoformat()
        month_start = today_d.replace(day=1).isoformat()
        lib_added = _cnt("SELECT COUNT(*) FROM roadmaps WHERE is_library=1 AND substr(created_at,1,10) >= ?", (month_start,))
        trends = {
            "total_users": _trend(
                _cnt("SELECT COUNT(*) FROM users WHERE substr(created_at,1,10) >= ?", (d7,)),
                _cnt("SELECT COUNT(*) FROM users WHERE substr(created_at,1,10) BETWEEN ? AND ?", (d14, d7_end)),
                "vs last week"),
            "roadmaps_in_library": {"pct": None if lib_added else 0, "label": f"{lib_added} added this month", "note": ""},
            "roadmaps_generated": _trend(
                _cnt("SELECT COUNT(*) FROM activity WHERE kind='roadmap_generated' AND substr(created_at,1,10) >= ?", (d7,)),
                _cnt("SELECT COUNT(*) FROM activity WHERE kind='roadmap_generated' AND substr(created_at,1,10) BETWEEN ? AND ?", (d14, d7_end)),
                "vs last week"),
            "tasks_submitted_today": _trend(subs_today,
                _cnt("SELECT COUNT(*) FROM submissions WHERE substr(created_at,1,10) = ?", (yday,)),
                "vs yesterday"),
            "active_users_7d": _trend(active7,
                _cnt("SELECT COUNT(DISTINCT user_id) FROM progress WHERE date BETWEEN ? AND ?", (d14, d7_end)),
                "vs last 7 days"),
        }
        # roadmaps generated per day, last 30 days
        series_rows = dict(conn.execute(
            "SELECT substr(created_at,1,10), COUNT(*) FROM activity "
            "WHERE kind='roadmap_generated' AND substr(created_at,1,10) >= ? "
            "GROUP BY 1", ((today_d - timedelta(days=29)).isoformat(),)).fetchall())
        roadmap_activity = [
            {"date": (today_d - timedelta(days=i)).isoformat(),
             "count": series_rows.get((today_d - timedelta(days=i)).isoformat(), 0)}
            for i in range(29, -1, -1)]
        # share by type from real times_used, top 3 + Other
        type_rows = conn.execute(
            "SELECT title, SUM(times_used) AS uses FROM roadmaps "
            "WHERE times_used > 0 GROUP BY title ORDER BY uses DESC").fetchall()
        by_type = [{"title": r["title"], "count": r["uses"]} for r in type_rows[:3]]
        other = sum(r["uses"] for r in type_rows[3:])
        if other:
            by_type.append({"title": "Other", "count": other})
        most_used = []
        for r in conn.execute(
                "SELECT * FROM roadmaps WHERE times_used > 0 ORDER BY times_used DESC LIMIT 3"):
            data = jloads(r["data"], {})
            weeks = sum(len(m.get("weeks", [])) for m in data.get("months", []))
            most_used.append({"slug": r["slug"], "title": r["title"], "uses": r["times_used"],
                              "weeks": weeks, "days": r["total_days"]})
        return {
            "total_users": total_users,
            "roadmaps_in_library": lib,
            "roadmaps_generated": generated,
            "tasks_submitted_today": subs_today,
            "active_users_7d": active7,
            "recent_activity": _activity_items(conn, recent),
            "today_progress": {"done": done, "total": total, "percent": pct},
            "trends": trends,
            "roadmap_activity": roadmap_activity,
            "roadmaps_by_type": by_type,
            "most_used": most_used,
        }
    finally:
        conn.close()


def _user_summary(conn, u):
    profile = profile_to_dict(get_profile_row(conn, u["id"])) or {}
    cur = get_user_roadmap_slug(conn, u["id"])
    rm = get_roadmap(conn, cur["roadmap_slug"]) if cur and cur.get("roadmap_slug") else None
    total_days = rm["total_days"] if rm else 0
    done_days = _done_days_all(conn, u["id"])
    pct = round(len(done_days) / total_days * 100) if total_days else 0
    return {
        "id": u["id"], "name": u["name"], "username": u.get("username"),
        "email": u["email"], "plan": u.get("plan") or "free",
        "goal": profile.get("goal"), "level": profile.get("level"),
        "current_roadmap": ({"slug": rm["slug"], "title": rm["title"]} if rm else None),
        "progress_percent": pct,
        "is_active": bool(u.get("is_active")), "is_admin": bool(u.get("is_admin")),
        "joined_at": u.get("created_at"),
    }


@router.get("/users")
def list_users(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [_user_summary(conn, row_to_dict(r)) for r in rows]
    finally:
        conn.close()


def _check_user_id(user_id: int):
    # Beyond SQLite's int64 the query itself used to crash with a 500.
    if not 1 <= user_id <= 2**63 - 1:
        raise HTTPException(status_code=404, detail="User not found")


@router.get("/users/{user_id}")
def get_user(user_id: int, admin: dict = Depends(require_admin)):
    _check_user_id(user_id)
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
        user = row_to_dict(row)
        profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
        cur = get_user_roadmap_slug(conn, user_id)
        rm = get_roadmap(conn, cur["roadmap_slug"]) if cur and cur.get("roadmap_slug") else None
        tasks = [row_to_dict(r) for r in conn.execute(
            "SELECT * FROM tasks WHERE user_id = ? ORDER BY day, kind", (user_id,))]
        progress = compute_progress(conn, user_id)
        return {"user": _user_summary(conn, user), "profile": profile,
                "current_roadmap": rm, "tasks": tasks, "progress": progress}
    finally:
        conn.close()


class UserCreate(BaseModel):
    name: str = Field(max_length=100)
    username: str = Field(max_length=30)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    is_admin: bool = False


_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")


def _check_identity_free(conn, username, email, exclude_id=None):
    if not _USERNAME_RE.match((username or "").strip()):
        raise HTTPException(status_code=400, detail=(
            "Username must be 3-30 characters, letters, numbers, underscore "
            "or dot only — no spaces."))
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$", (email or "").strip()):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    q = "SELECT id FROM users WHERE lower(username) = ?"
    args = [(username or "").strip().lower()]
    if exclude_id is not None:
        q += " AND id != ?"; args.append(exclude_id)
    if conn.execute(q, args).fetchone():
        raise HTTPException(status_code=400, detail="Username is already taken")
    q = "SELECT id FROM users WHERE lower(email) = ?"
    args = [(email or "").strip().lower()]
    if exclude_id is not None:
        q += " AND id != ?"; args.append(exclude_id)
    if conn.execute(q, args).fetchone():
        raise HTTPException(status_code=400, detail="Email already registered")


@router.post("/users")
def create_user(body: UserCreate, admin: dict = Depends(require_admin)):
    """Admin creates a user account directly (full CRUD from the panel)."""
    if len(body.password or "") < 4:
        raise HTTPException(status_code=400, detail="Password too short")
    if not (body.name or "").strip():
        raise HTTPException(status_code=400, detail="Name is required")
    conn = connect()
    try:
        _check_identity_free(conn, body.username, body.email)
        cur = conn.execute(
            """INSERT INTO users (name, username, email, password_hash, is_admin, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (body.name.strip(), body.username.strip(), body.email.strip().lower(),
             hash_password(body.password), 1 if body.is_admin else 0, now_iso()),
        )
        user_id = cur.lastrowid
        conn.commit()
        created = row_to_dict(conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        return _user_summary(conn, created)
    finally:
        conn.close()


class UserPatch(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None
    name: str | None = Field(default=None, max_length=100)
    username: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=254)
    password: str | None = Field(default=None, max_length=256)


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, admin: dict = Depends(require_admin)):
    _check_user_id(user_id)
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
        current = row_to_dict(row)
        # Same guards as delete: the last admin must not demote or
        # deactivate themselves (one wrong click = panel lockout).
        if current.get("is_admin") and (body.is_admin is False or body.is_active is False):
            admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE is_admin = 1 AND is_active = 1").fetchone()[0]
            if admins <= 1:
                raise HTTPException(
                    status_code=400,
                    detail="Cannot demote or deactivate the last admin account")
            if admin.get("id") == user_id:
                raise HTTPException(
                    status_code=400,
                    detail="You cannot demote or deactivate your own admin account")
        if body.name is not None:
            if not body.name.strip():
                raise HTTPException(status_code=400, detail="Name must not be empty")
            conn.execute("UPDATE users SET name = ? WHERE id = ?",
                         (body.name.strip(), user_id))
        if body.username is not None or body.email is not None:
            new_username = body.username if body.username is not None else current.get("username")
            new_email = body.email if body.email is not None else current.get("email")
            _check_identity_free(conn, new_username, new_email, exclude_id=user_id)
            conn.execute("UPDATE users SET username = ?, email = ? WHERE id = ?",
                         (new_username.strip(), new_email.strip().lower(), user_id))
        if body.password:
            if len(body.password) < 4:
                raise HTTPException(status_code=400, detail="Password too short")
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (hash_password(body.password), user_id))
        if body.is_active is not None:
            conn.execute("UPDATE users SET is_active = ? WHERE id = ?",
                         (1 if body.is_active else 0, user_id))
        if body.is_admin is not None:
            conn.execute("UPDATE users SET is_admin = ? WHERE id = ?",
                         (1 if body.is_admin else 0, user_id))
        conn.commit()
        updated = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        return _user_summary(conn, updated)
    finally:
        conn.close()


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin: dict = Depends(require_admin)):
    """Admin deletes a user and all of their data. Guards: an admin cannot
    delete their own account, and the last admin cannot be deleted."""
    _check_user_id(user_id)
    if admin.get("id") == user_id:
        raise HTTPException(status_code=400, detail="You cannot delete your own admin account")
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
        target = row_to_dict(row)
        if target.get("is_admin"):
            admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE is_admin = 1").fetchone()[0]
            if admins <= 1:
                raise HTTPException(status_code=400, detail="Cannot delete the last admin account")
        # Remove everything belonging to this user, then the account itself.
        conn.execute(
            "DELETE FROM chat_messages WHERE thread_id IN "
            "(SELECT id FROM chat_threads WHERE user_id = ?)", (user_id,))
        for table in ("chat_threads", "chat_state", "profiles", "user_roadmaps",
                      "tasks", "submissions", "progress", "activity"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return {"ok": True, "deleted_user_id": user_id, "name": target.get("name")}
    finally:
        conn.close()


@router.get("/roadmaps")
def admin_list_roadmaps(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM roadmaps WHERE is_library = 1 ORDER BY title").fetchall()
        out = []
        for r in rows:
            data = jloads(r["data"], {})
            weeks = sum(len(m.get("weeks", [])) for m in data.get("months", []))
            out.append({"slug": r["slug"], "title": r["title"], "weeks": weeks,
                        "days": r["total_days"], "times_used": r["times_used"],
                        "goal": r["goal"], "level": r["level"], "duration": r["duration"]})
        return out
    finally:
        conn.close()


@router.get("/roadmaps/{slug}")
def admin_get_roadmap(slug: str, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        rm = get_roadmap(conn, slug)
    finally:
        conn.close()
    if not rm:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    return rm


class RoadmapCreate(BaseModel):
    slug: str | None = Field(default=None, max_length=100)
    title: str = Field(max_length=200)
    goal: str | None = Field(default=None, max_length=200)
    level: str | None = Field(default="Beginner", max_length=50)
    duration: str | None = Field(default="2 months", max_length=50)
    description: str | None = Field(default=None, max_length=2000)
    months: list | None = None
    data: dict | None = None


def _validate_months(months):
    """months must be a list of month dicts, each with a weeks list of
    week dicts, each with a days list. Anything else used to crash the
    total-days sum with a 500 — reject it cleanly instead."""
    if months is None:
        return
    if not isinstance(months, list) or len(months) > 60:
        raise HTTPException(status_code=400, detail="months must be a list")
    for month in months:
        if not isinstance(month, dict):
            raise HTTPException(status_code=400, detail="each month must be an object")
        weeks = month.get("weeks", [])
        if not isinstance(weeks, list) or len(weeks) > 12:
            raise HTTPException(status_code=400, detail="weeks must be a list")
        for week in weeks:
            if not isinstance(week, dict):
                raise HTTPException(status_code=400, detail="each week must be an object")
            days = week.get("days", [])
            if not isinstance(days, list) or len(days) > 31:
                raise HTTPException(status_code=400, detail="days must be a list")


def _validate_roadmap_data(data):
    if data is None:
        return
    if len(jdumps(data)) > 2_000_000:
        raise HTTPException(status_code=400, detail="Roadmap data is too large")
    _validate_months(data.get("months"))


@router.post("/roadmaps")
def admin_create_roadmap(body: RoadmapCreate, admin: dict = Depends(require_admin)):
    if not body.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    if body.slug and not re.match(r"^[a-z0-9][a-z0-9-]*$", body.slug):
        raise HTTPException(
            status_code=400,
            detail="Slug may only contain lowercase letters, numbers and dashes")
    _validate_months(body.months)
    _validate_roadmap_data(body.data)
    slug = body.slug or slugify(body.title)
    conn = connect()
    try:
        if conn.execute("SELECT 1 FROM roadmaps WHERE slug = ?", (slug,)).fetchone():
            raise HTTPException(status_code=400, detail="Slug already exists")
        data = body.data or {"months": body.months or []}
        data = dict(data)
        data.setdefault("slug", slug)
        data.setdefault("title", body.title)
        data.setdefault("template", False)
        total_days = sum(len(w.get("days", [])) for m in data.get("months", [])
                         for w in m.get("weeks", []))
        conn.execute(
            """INSERT INTO roadmaps (slug, title, goal, level, duration, total_days,
               description, data, is_library, times_used, created_by, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)""",
            (slug, body.title, body.goal, body.level, body.duration, total_days,
             body.description, jdumps(data), f"admin:{admin['id']}", now_iso()),
        )
        conn.commit()
        return get_roadmap(conn, slug)
    finally:
        conn.close()


class RoadmapUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    goal: str | None = Field(default=None, max_length=200)
    level: str | None = Field(default=None, max_length=50)
    duration: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=2000)
    months: list | None = None
    data: dict | None = None


@router.put("/roadmaps/{slug}")
def admin_update_roadmap(slug: str, body: RoadmapUpdate, admin: dict = Depends(require_admin)):
    if body.title is not None and not body.title.strip():
        raise HTTPException(status_code=400, detail="Title must not be empty")
    _validate_months(body.months)
    _validate_roadmap_data(body.data)
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM roadmaps WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Roadmap not found")
        data = jloads(row["data"], {})
        if body.data is not None:
            data = body.data
        if body.months is not None:
            data["months"] = body.months
        total_days = sum(len(w.get("days", [])) for m in data.get("months", [])
                         for w in m.get("weeks", []))
        conn.execute(
            """UPDATE roadmaps SET title=COALESCE(?, title), goal=COALESCE(?, goal),
               level=COALESCE(?, level), duration=COALESCE(?, duration),
               description=COALESCE(?, description), data=?, total_days=?
               WHERE slug=?""",
            (body.title, body.goal, body.level, body.duration, body.description,
             jdumps(data), total_days or row["total_days"], slug),
        )
        conn.commit()
        return get_roadmap(conn, slug)
    finally:
        conn.close()


@router.delete("/roadmaps/{slug}")
def admin_delete_roadmap(slug: str, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        if conn.execute("SELECT 1 FROM roadmaps WHERE slug = ?", (slug,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Roadmap not found")
        # Detach users whose current roadmap this is.
        conn.execute("DELETE FROM user_roadmaps WHERE roadmap_slug = ?", (slug,))
        conn.execute("DELETE FROM roadmaps WHERE slug = ?", (slug,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


# ---- Providers & custom models --------------------------------------------
# Keys are Fernet-encrypted at rest and NEVER returned by any endpoint:
# responses carry only key_set (bool). Leaving the key field blank on
# edit keeps the stored key — there is no path that blanks it.


@router.get("/providers")
def list_providers(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        return {
            "active_provider": prov.get_active_provider_id(conn),
            "providers": prov.list_providers_public(conn),
            "presets": prov.PRESETS,
        }
    finally:
        conn.close()


class ProviderKeyIn(BaseModel):
    api_key: str = Field(max_length=4096)


@router.post("/providers/{slug}/key")
def set_provider_key(slug: str, body: ProviderKeyIn, admin: dict = Depends(require_admin)):
    slug = slug.lower()
    if slug not in prov.PROVIDERS:
        raise HTTPException(status_code=404, detail="Unknown provider")
    key = (body.api_key or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="API key must not be empty")
    conn = connect()
    try:
        prov.set_provider_key(conn, slug, key)
        return {"ok": True, "slug": slug, "key_set": True}
    finally:
        conn.close()


@router.post("/providers/{slug}/activate")
def activate_provider(slug: str, admin: dict = Depends(require_admin)):
    slug = slug.lower()
    if slug not in prov.PROVIDERS:
        raise HTTPException(status_code=404, detail="Unknown provider")
    conn = connect()
    try:
        if not prov.provider_configured(conn, slug):
            raise HTTPException(
                status_code=400,
                detail=f"Add an API key for {prov.PROVIDERS[slug]['label']} first.",
            )
        prov.set_active_provider_id(conn, slug)
        return {"ok": True, "active_provider": slug}
    finally:
        conn.close()


class ProviderModelIn(BaseModel):
    model: str = Field(max_length=200)


@router.post("/providers/{slug}/model")
def set_provider_model(slug: str, body: ProviderModelIn, admin: dict = Depends(require_admin)):
    slug = slug.lower()
    if slug not in prov.PROVIDERS:
        raise HTTPException(status_code=404, detail="Unknown provider")
    model = (body.model or "").strip()
    if not model:
        raise HTTPException(status_code=400, detail="Model must not be empty")
    conn = connect()
    try:
        prov.set_provider_model(conn, slug, model)
        return prov.provider_public(conn, slug)
    finally:
        conn.close()


@router.post("/providers/{slug}/test")
async def test_provider_endpoint(slug: str, admin: dict = Depends(require_admin)):
    slug = slug.lower()
    # Built-in providers (groq/gemini/claude) and custom models
    # (custom:<slug>, e.g. the trained Hunar Model) can both be tested.
    if slug not in prov.PROVIDERS and not slug.startswith(prov.CUSTOM_PREFIX):
        raise HTTPException(status_code=404, detail="Unknown provider")
    conn = connect()
    try:
        return await test_provider(conn, slug)
    finally:
        conn.close()


@router.post("/provider/test-active")
async def test_active_provider(admin: dict = Depends(require_admin)):
    """Real check of whichever provider/model is currently active
    (built-in or custom) — used by the dashboard Provider status card."""
    conn = connect()
    try:
        active_id = prov.get_active_provider_id(conn)
        result = await test_provider(conn, active_id)
        return {"active_provider": active_id, **result}
    finally:
        conn.close()


def _unique_slug(conn, base: str) -> str:
    slug = slugify(base) or "model"
    candidate = slug
    n = 2
    while conn.execute(
        "SELECT 1 FROM custom_models WHERE slug = ?", (candidate,)
    ).fetchone():
        candidate = f"{slug}-{n}"
        n += 1
    return candidate


def _valid_base_url(url: str) -> bool:
    # Real http(s) URL with a host and no spaces/control characters
    # ("http://" alone and "https://x y" used to pass).
    if not url or len(url) > 500 or any(c.isspace() for c in url):
        return False
    from urllib.parse import urlparse
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


@router.get("/models")
def list_custom_models(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        return prov.list_custom_models_public(conn)
    finally:
        conn.close()


class CustomModelCreate(BaseModel):
    provider: str = Field(max_length=50)
    model: str = Field(max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str = Field(default="", max_length=4096)
    display_name: str | None = Field(default=None, max_length=100)


@router.post("/models")
def create_custom_model(body: CustomModelCreate, admin: dict = Depends(require_admin)):
    provider = (body.provider or "").strip().lower()
    model = (body.model or "").strip()
    api_key = (body.api_key or "").strip()
    if provider not in prov.PRESET_MAP and provider != "custom":
        raise HTTPException(status_code=400, detail="Unknown provider preset")
    if not model:
        raise HTTPException(status_code=400, detail="Model must not be empty")
    base_url = (body.base_url or "").strip()
    if not base_url and provider in prov.PRESET_MAP:
        base_url = prov.PRESET_MAP[provider]["base_url"]
    # HF Space: key (HF token) is optional.
    if not api_key and "hf.space" not in base_url.lower():
        raise HTTPException(status_code=400, detail="API key must not be empty")
    if not _valid_base_url(base_url):
        raise HTTPException(
            status_code=400,
            detail="base_url must be an http(s) URL, e.g. https://api.moonshot.ai/v1.",
        )
    display_name = (body.display_name or "").strip() or model
    conn = connect()
    try:
        # Never create a duplicate of an existing model (same base URL
        # + same model id) — return the existing row instead. This
        # stops a second Hunar appearing beside the auto-connected one.
        existing = conn.execute(
            "SELECT * FROM custom_models WHERE lower(rtrim(base_url, '/')) = ? "
            "AND lower(model) = ?",
            (base_url.rstrip("/").lower(), model.lower())).fetchone()
        if existing is not None:
            return prov.custom_model_public(existing)
        slug = _unique_slug(conn, display_name)
        conn.execute(
            """INSERT INTO custom_models
               (slug, provider, model, display_name, base_url, api_key_encrypted,
                is_active, status, last_error, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 1, 'unknown', '', ?)""",
            (slug, provider, model, display_name, base_url, encrypt_key(api_key),
             now_iso()),
        )
        conn.commit()
        return prov.custom_model_public(prov.get_custom_model(conn, slug))
    finally:
        conn.close()


class CustomModelUpdate(BaseModel):
    provider: str | None = Field(default=None, max_length=50)
    model: str | None = Field(default=None, max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=4096)
    display_name: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


@router.put("/models/{slug}")
def update_custom_model(slug: str, body: CustomModelUpdate, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        row = prov.get_custom_model(conn, slug)
        if row is None:
            raise HTTPException(status_code=404, detail="Custom model not found")
        provider = (body.provider or row["provider"]).strip().lower()
        if provider not in prov.PRESET_MAP and provider != "custom":
            raise HTTPException(status_code=400, detail="Unknown provider preset")
        base_url = (body.base_url if body.base_url is not None else row["base_url"]).strip()
        if not _valid_base_url(base_url):
            raise HTTPException(status_code=400, detail="base_url must be an http(s) URL.")
        model = (body.model if body.model is not None else row["model"]).strip()
        if not model:
            raise HTTPException(status_code=400, detail="Model must not be empty")
        display_name = (body.display_name if body.display_name is not None
                        else row["display_name"]).strip() or model
        conn.execute(
            """UPDATE custom_models SET provider=?, model=?, display_name=?,
               base_url=?, is_active=? WHERE slug=?""",
            (provider, model, display_name, base_url,
             1 if (body.is_active if body.is_active is not None else row["is_active"]) else 0,
             slug),
        )
        # A blank/missing key keeps the stored key — there is no path
        # that blanks it.
        if (body.api_key or "").strip():
            conn.execute(
                "UPDATE custom_models SET api_key_encrypted = ? WHERE slug = ?",
                (encrypt_key(body.api_key.strip()), slug),
            )
        conn.commit()
        return prov.custom_model_public(prov.get_custom_model(conn, slug))
    finally:
        conn.close()


@router.delete("/models/{slug}")
def delete_custom_model(slug: str, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        row = prov.get_custom_model(conn, slug)
        if row is None:
            raise HTTPException(status_code=404, detail="Custom model not found")
        was_active = (prov.get_setting(conn, "active_provider", "")
                      == f"{prov.CUSTOM_PREFIX}{slug}")
        # Remember the deletion so auto-connect/auto-register never
        # recreates a Hunar row the admin deliberately removed.
        prov.note_custom_model_deleted(conn, row)
        conn.execute("DELETE FROM custom_models WHERE slug = ?", (slug,))
        if was_active:
            prov.set_active_provider_id(conn, prov.DEFAULT_PROVIDER)
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@router.post("/models/{slug}/activate")
def activate_custom_model(slug: str, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        row = prov.get_custom_model(conn, slug)
        if row is None:
            raise HTTPException(status_code=404, detail="Custom model not found")
        from ..crypto import decrypt_key
        if not decrypt_key(row["api_key_encrypted"] or "") and \
                "hf.space" not in (row["base_url"] or "").lower():
            raise HTTPException(status_code=400, detail="Add an API key for this model first.")
        if not row["is_active"]:
            raise HTTPException(status_code=400, detail="This model is disabled.")
        prov.set_active_provider_id(conn, f"{prov.CUSTOM_PREFIX}{slug}")
        return {"ok": True, "active_provider": f"{prov.CUSTOM_PREFIX}{slug}"}
    finally:
        conn.close()


@router.get("/models/fetch")
def fetch_models_get(provider: str = Query(default="", max_length=50),
                     base_url: str = Query(default="", max_length=500),
                     admin: dict = Depends(require_admin)):
    # No api_key query parameter: keys in URLs end up in server logs and
    # browser history. The POST variant takes the key in the body; this
    # GET only ever uses the already-stored key.
    conn = connect()
    try:
        ok, result = fetch_models_for(conn, provider, None, base_url or None)
    finally:
        conn.close()
    if ok:
        return {"ok": True, "models": result}
    return {"ok": False, "error": result}


class FetchModelsIn(BaseModel):
    provider: str = Field(max_length=50)
    api_key: str | None = Field(default=None, max_length=4096)
    base_url: str | None = Field(default=None, max_length=500)


@router.post("/models/fetch")
def fetch_models_post(body: FetchModelsIn, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        ok, result = fetch_models_for(conn, body.provider, body.api_key, body.base_url)
    finally:
        conn.close()
    if ok:
        return {"ok": True, "models": result}
    return {"ok": False, "error": result}


def _streak_for(conn, user_id, on_date):
    streak = 0
    d = on_date
    while True:
        row = conn.execute(
            "SELECT days_done FROM progress WHERE user_id = ? AND date = ?",
            (user_id, d.isoformat())).fetchone()
        if row and jloads(row["days_done"], []):
            streak += 1
            d -= timedelta(days=1)
        elif d == on_date:
            d -= timedelta(days=1)
            continue
        else:
            break
    return streak


@router.get("/reports")
def reports(date: str = Query(default=None), admin: dict = Depends(require_admin)):
    if date is None:
        date = today_str()
    try:
        on_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    conn = connect()
    try:
        users = []
        for r in conn.execute("SELECT * FROM users ORDER BY id"):
            u = row_to_dict(r)
            row = conn.execute(
                "SELECT days_done FROM progress WHERE user_id = ? AND date = ?",
                (u["id"], date)).fetchone()
            done = len(jloads(row["days_done"], [])) if row else 0
            cur = get_user_roadmap_slug(conn, u["id"])
            rm = get_roadmap(conn, cur["roadmap_slug"]) if cur and cur.get("roadmap_slug") else None
            total = rm["total_days"] if rm else 0
            all_done = set()
            for pr in conn.execute(
                    "SELECT days_done FROM progress WHERE user_id = ?", (u["id"],)):
                all_done.update(d for d in jloads(pr["days_done"], [])
                                if isinstance(d, int) and 1 <= d <= total)
            users.append({"user_id": u["id"], "name": u["name"],
                          "done": done, "remaining": max(total - len(all_done), 0),
                          "percent": round(len(all_done) / total * 100) if total else 0,
                          "streak": _streak_for(conn, u["id"], on_date)})
        gens = conn.execute(
            "SELECT * FROM activity WHERE kind = 'roadmap_generated' AND substr(created_at, 1, 10) = ? ORDER BY id DESC",
            (date,)).fetchall()
        subs = [row_to_dict(r) for r in conn.execute(
            "SELECT * FROM submissions WHERE substr(created_at, 1, 10) = ? ORDER BY id DESC",
            (date,)).fetchall()]
        for s in subs:
            s["user_name"] = _user_name(conn, s["user_id"])
        return {"date": date, "users": users,
                "generations": _activity_items(conn, gens), "submissions": subs}
    finally:
        conn.close()


@router.get("/activity")
def activity(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM activity ORDER BY id DESC LIMIT 50").fetchall()
        return _activity_items(conn, rows)
    finally:
        conn.close()


# ---- integrations (Brevo/SMTP email + Google sign-in) + own password --
from .. import mailer as _mailer
from ..auth import verify_password as _verify_password


class IntegrationsIn(BaseModel):
    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: str | None = Field(default=None, max_length=10)
    smtp_user: str | None = Field(default=None, max_length=254)
    smtp_password: str | None = Field(default=None, max_length=4096)
    smtp_from: str | None = Field(default=None, max_length=254)
    google_client_id: str | None = Field(default=None, max_length=255)
    tavily_api_key: str | None = Field(default=None, max_length=4096)
    brevo_api_key: str | None = Field(default=None, max_length=4096)
    brevo_sender_email: str | None = Field(default=None, max_length=254)


@router.get("/integrations")
def get_integrations(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        return _mailer.integrations(conn)
    finally:
        conn.close()


@router.put("/integrations")
def put_integrations(body: IntegrationsIn, admin: dict = Depends(require_admin)):
    # Reject values that can only break later ("not-a-port" used to be
    # saved and then blew up inside the mailer at send time).
    if body.smtp_port is not None and body.smtp_port.strip():
        port = body.smtp_port.strip()
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            raise HTTPException(
                status_code=400, detail="SMTP port must be a number between 1 and 65535")
    for label, value in (("SMTP host", body.smtp_host),
                         ("Google Client ID", body.google_client_id)):
        if value and any(c.isspace() for c in value.strip()):
            raise HTTPException(status_code=400, detail=f"{label} must not contain spaces")
    if body.smtp_from and body.smtp_from.strip() and not re.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$", body.smtp_from.strip()):
        raise HTTPException(status_code=400, detail="SMTP From must be a valid email address")
    if body.brevo_sender_email and body.brevo_sender_email.strip() and not re.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$", body.brevo_sender_email.strip()):
        raise HTTPException(status_code=400, detail="Brevo sender must be a valid email address")
    if body.brevo_api_key and any(c.isspace() for c in body.brevo_api_key.strip()):
        raise HTTPException(status_code=400, detail="Brevo API key must not contain spaces")
    conn = connect()
    try:
        _mailer.save_integrations(conn, body.model_dump())
        return _mailer.integrations(conn)
    finally:
        conn.close()


@router.get("/site-settings")
def get_site_settings_endpoint(admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        return get_site_settings(conn)
    finally:
        conn.close()


@router.put("/site-settings")
def put_site_settings(body: dict, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        return save_site_settings(conn, body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        conn.close()


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


@router.post("/change-password")
def change_own_password(body: ChangePasswordIn, admin: dict = Depends(require_admin)):
    if len(body.new_password) < 4:
        raise HTTPException(status_code=400, detail="Password too short")
    conn = connect()
    try:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?",
                           (admin["id"],)).fetchone()
        if not row or not _verify_password(body.current_password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Current password is wrong")
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                     (hash_password(body.new_password), admin["id"]))
        conn.commit()
        return {"ok": True, "message": "Password changed."}
    finally:
        conn.close()


@router.get("/submissions/{submission_id}/file")
def download_submission_file(submission_id: int,
                             admin: dict = Depends(require_admin)):
    """Admin downloads a student's uploaded assignment file."""
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM submissions WHERE id = ?",
                           (submission_id,)).fetchone()
    finally:
        conn.close()
    if row is None or not row["filename"]:
        raise HTTPException(status_code=404, detail="No file for this submission")
    safe = "".join(c for c in row["filename"] if c.isalnum() or c in ("-", "_", "."))
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "..", "uploads", f"{row['user_id']}_{row['day']}_{safe}")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Uploaded file not found")
    return FileResponse(path, filename=row["filename"])
