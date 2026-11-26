"""Admin panel API — custom (LangChain/LangSmith ship no user-facing panel).

All endpoints require a JWT with is_admin=true (else 403).
Never returns any API key value.
"""
import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..auth import require_admin
from ..db import (connect, get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps,
                  jloads, now_iso, profile_to_dict, roadmap_row_to_dict, row_to_dict,
                  today_str)
from ..groq import GROQ_MODEL, groq_chat, groq_key_set, slugify
from ..services import _done_days_all, compute_progress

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
        return {
            "total_users": total_users,
            "roadmaps_in_library": lib,
            "roadmaps_generated": generated,
            "tasks_submitted_today": subs_today,
            "active_users_7d": active7,
            "recent_activity": _activity_items(conn, recent),
            "today_progress": {"done": done, "total": total, "percent": pct},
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
        "id": u["id"], "name": u["name"], "email": u["email"],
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


@router.get("/users/{user_id}")
def get_user(user_id: int, admin: dict = Depends(require_admin)):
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


class UserPatch(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, admin: dict = Depends(require_admin)):
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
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
    slug: str | None = None
    title: str
    goal: str | None = None
    level: str | None = "Beginner"
    duration: str | None = "2 months"
    description: str | None = None
    months: list | None = None
    data: dict | None = None


@router.post("/roadmaps")
def admin_create_roadmap(body: RoadmapCreate, admin: dict = Depends(require_admin)):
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
    title: str | None = None
    goal: str | None = None
    level: str | None = None
    duration: str | None = None
    description: str | None = None
    months: list | None = None
    data: dict | None = None


@router.put("/roadmaps/{slug}")
def admin_update_roadmap(slug: str, body: RoadmapUpdate, admin: dict = Depends(require_admin)):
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


@router.get("/providers")
def providers(admin: dict = Depends(require_admin)):
    return {"provider": "groq", "model": GROQ_MODEL, "key_set": groq_key_set()}


@router.post("/providers/test")
async def providers_test(admin: dict = Depends(require_admin)):
    if not groq_key_set():
        return {"ok": False, "error": "GROQ_API_KEY not set"}
    try:
        text, latency_ms = await groq_chat(
            [{"role": "user", "content": "Reply with exactly: OK"}], timeout=60.0)
        return {"ok": True, "latency_ms": latency_ms, "reply": text.strip()[:50]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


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
            users.append({"user_id": u["id"], "name": u["name"],
                          "done": done, "remaining": max(total - done, 0),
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
