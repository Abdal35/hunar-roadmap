"""Progress + reminders router."""
from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..db import connect
from ..services import build_today, compute_progress
from ..providers import get_setting, set_setting
from ..site_settings import get_site_setting

router = APIRouter(tags=["progress"])


@router.get("/api/progress")
def progress(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        return compute_progress(conn, user["id"])
    finally:
        conn.close()


@router.get("/api/reminders")
def reminders(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        if not get_site_setting(conn, "reminders_enabled"):
            return []
        t = build_today(conn, user["id"])
        # No roadmap yet -> no real pending tasks. build_today falls back to
        # a default Day 1 when there is no roadmap, so without this check a
        # brand-new user would get a reminder about tasks they never started.
        if not t.get("roadmap_slug"):
            return []
        pending = [x for x in t["tasks"] if not x["done"]]
        if not pending:
            return []
        assignment = next((x for x in t["tasks"] if x["kind"] == "assignment"), pending[0])
        return [{
            "id": f"reminder-{t['day']}",
            "title": f"Reminder · {len(pending)} task{'s' if len(pending) > 1 else ''} pending",
            "detail": assignment["title"],
            "day": t["day"],
            "action": "tasks",
        }]
    finally:
        conn.close()


@router.post("/api/usage/ping")
def usage_ping():
    """Anonymous usage count — sent ONLY when the user turned on
    'Share anonymous usage data' in Settings. No user id, no content:
    just a running total the admin can see in the settings table."""
    conn = connect()
    try:
        n = int(get_setting(conn, "usage_ping_count", "0") or 0) + 1
        set_setting(conn, "usage_ping_count", str(n))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
