"""Tasks router: today, mark done, submit, submissions list."""
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..db import (connect, jdumps, jloads, log_activity, now_iso, today_str)
from ..services import advance_current_day, build_today, get_current_day, get_roadmap, task_done_map

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "uploads")

MAX_DAY = 1000            # a roadmap day, never a negative/huge number
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _check_day(day: int):
    if not 1 <= day <= MAX_DAY:
        raise HTTPException(status_code=400, detail="Invalid day")


def _check_day_in_roadmap(conn, user_id: int, day: int):
    """Day must belong to the user's actual roadmap (day 999 on a
    56-day roadmap used to be accepted and counted in progress)."""
    slug, _ = get_current_day(conn, user_id)
    roadmap = get_roadmap(conn, slug) if slug else None
    if not roadmap:
        raise HTTPException(status_code=400, detail="Generate a roadmap first.")
    if day > (roadmap.get("total_days") or 0):
        raise HTTPException(status_code=400, detail="That day is not in your roadmap.")


def _record_day_progress(conn, user_id: int, day: int):
    """Record a fully-done day in progress (days_done + 30 minutes)."""
    today = today_str()
    row = conn.execute("SELECT days_done, minutes FROM progress WHERE user_id = ? AND date = ?",
                       (user_id, today)).fetchone()
    days_done = jloads(row["days_done"], []) if row else []
    minutes = row["minutes"] if row else 0
    if day not in days_done:
        days_done.append(day)
        minutes += 30
    conn.execute(
        """INSERT INTO progress (user_id, date, minutes, days_done) VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id, date) DO UPDATE SET minutes=excluded.minutes,
           days_done=excluded.days_done""",
        (user_id, today, minutes, jdumps(days_done)),
    )
    advance_current_day(conn, user_id)


def _unrecord_day_progress(conn, user_id: int, day: int):
    """Remove a day from progress when one of its tasks is reopened
    (whichever date it was completed on). Minutes stay (the time was
    really spent); only the done-day is removed."""
    for row in conn.execute(
            "SELECT date, days_done FROM progress WHERE user_id = ?",
            (user_id,)).fetchall():
        days_done = jloads(row["days_done"], [])
        if day in days_done:
            days_done.remove(day)
            conn.execute(
                "UPDATE progress SET days_done = ? WHERE user_id = ? AND date = ?",
                (jdumps(days_done), user_id, row["date"]))
    advance_current_day(conn, user_id)


def _maybe_complete_day(conn, user_id: int, day: int):
    """If all of the day's tasks are done (e.g. the assignment was just
    submitted and watch/read were already done), record the day in progress."""
    done = task_done_map(conn, user_id, day)
    if done.get("watch") and done.get("read") and done.get("assignment"):
        _record_day_progress(conn, user_id, day)


@router.get("/today")
def today(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        return build_today(conn, user["id"])
    finally:
        conn.close()


class ToggleIn(BaseModel):
    kind: str = Field(max_length=20)


@router.post("/{day}/toggle")
def toggle_task(day: int, body: ToggleIn, user: dict = Depends(get_current_user)):
    """Flip ONE of today's tasks (watch/read) and persist it, so a checked
    task stays checked after a refresh. The assignment is not toggled here
    — it is completed by submitting it. If all three tasks end up done the
    day is recorded in progress; reopening one removes it again."""
    _check_day(day)
    kind = (body.kind or "").strip()
    if kind not in ("watch", "read"):
        raise HTTPException(
            status_code=400,
            detail="Only the watch/read tasks can be toggled here; submit the assignment to complete it.")
    conn = connect()
    try:
        t = build_today(conn, user["id"])
        if day != t["day"]:
            raise HTTPException(status_code=400, detail="Only today's tasks can be toggled.")
        if kind not in [x["kind"] for x in t["tasks"]]:
            raise HTTPException(status_code=400, detail="Unknown task.")
        done_map = task_done_map(conn, user["id"], day)
        new_done = not done_map.get(kind, False)
        title = next((x["title"] for x in t["tasks"] if x["kind"] == kind), kind)
        conn.execute(
            """INSERT INTO tasks (user_id, day, kind, title, done) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(user_id, day, kind) DO UPDATE SET done=excluded.done""",
            (user["id"], day, kind, title, 1 if new_done else 0),
        )
        if new_done:
            _maybe_complete_day(conn, user["id"], day)
        else:
            _unrecord_day_progress(conn, user["id"], day)
        log_activity(conn, user["id"], "task_toggled",
                     f"Day {day} {kind} {'done' if new_done else 'reopened'}")
        conn.commit()
        return {"ok": True, "day": day, "kind": kind, "done": new_done}
    finally:
        conn.close()


@router.get("/submissions")
def list_submissions(user: dict = Depends(get_current_user)):
    """The user's submitted work, most recent first — what the Tasks page
    shows under 'Submitted Work'."""
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM submissions WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user["id"],)).fetchall()
        return {"submissions": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("/{day}/done")
def mark_done(day: int, user: dict = Depends(get_current_user)):
    _check_day(day)
    conn = connect()
    try:
        _check_day_in_roadmap(conn, user["id"], day)
        t = build_today(conn, user["id"])
        kinds = [x["kind"] for x in t["tasks"]]
        for kind in kinds:
            conn.execute(
                """INSERT INTO tasks (user_id, day, kind, title, done) VALUES (?, ?, ?, ?, 1)
                   ON CONFLICT(user_id, day, kind) DO UPDATE SET done=1""",
                (user["id"], day, kind, kind),
            )
        _record_day_progress(conn, user["id"], day)
        log_activity(conn, user["id"], "task_done", f"Day {day} tasks marked done")
        conn.commit()
        return {"ok": True, "done": True}
    finally:
        conn.close()


@router.post("/{day}/submit")
async def submit(day: int, request: Request, user: dict = Depends(get_current_user),
                 file: UploadFile | None = File(None)):
    _check_day(day)
    link = text = None
    filename = None
    ctype = request.headers.get("content-type", "")
    if "application/json" in ctype:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Invalid submission")
        link, text = body.get("link"), body.get("text")
    else:
        form = await request.form()
        link = form.get("link")
        text = form.get("text")
    # link/text must be plain strings (a dict/list/int used to crash the
    # SQLite insert with a 500) and reasonably sized.
    for value, limit, label in ((link, 2000, "Link"), (text, 20000, "Text")):
        if value is not None and not isinstance(value, str):
            raise HTTPException(status_code=400, detail=f"{label} must be text")
        if isinstance(value, str) and len(value) > limit:
            raise HTTPException(status_code=400, detail=f"{label} is too long")
    _conn = connect()
    try:
        _check_day_in_roadmap(_conn, user["id"], day)
    finally:
        _conn.close()
    # A submission must actually contain something, for a real roadmap
    # day, and uploads are documents/images only (no .exe etc).
    if not (isinstance(link, str) and link.strip()) and \
            not (isinstance(text, str) and text.strip()) and \
            not (file is not None and file.filename):
        raise HTTPException(
            status_code=400,
            detail="Add a link, write your work, or upload a file first.")
    if file is not None and file.filename:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt",
                       ".pptx", ".png", ".jpg", ".jpeg", ".gif", ".webp",
                       ".txt", ".md", ".csv", ".zip"):
            raise HTTPException(
                status_code=400,
                detail="That file type is not allowed. Upload a document, "
                       "spreadsheet, presentation, image, text or zip file.")
        filename = file.filename[:200]
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        safe = "".join(c for c in filename if c.isalnum() or c in ("-", "_", "."))
        path = os.path.join(UPLOAD_DIR, f"{user['id']}_{day}_{safe}")
        # Stream with a hard cap instead of reading an unbounded upload
        # into memory.
        size = 0
        with open(path, "wb") as f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    f.close()
                    os.remove(path)
                    raise HTTPException(
                        status_code=400, detail="File is too large (max 10 MB)")
                f.write(chunk)
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO submissions (user_id, day, link, text, filename, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], day, link, text, filename, now_iso()),
        )
        sub_id = cur.lastrowid
        conn.execute(
            """INSERT INTO tasks (user_id, day, kind, title, done, submitted_at, submission_link, submission_text)
               VALUES (?, ?, 'assignment', 'assignment', 1, ?, ?, ?)
               ON CONFLICT(user_id, day, kind) DO UPDATE SET done=1, submitted_at=excluded.submitted_at,
               submission_link=excluded.submission_link, submission_text=excluded.submission_text""",
            (user["id"], day, now_iso(), link, text),
        )
        # A submission counts in progress: if the day's other tasks are
        # done too, the whole day is now complete.
        _maybe_complete_day(conn, user["id"], day)
        log_activity(conn, user["id"], "task_submitted", f"Assignment submitted for day {day}")
        conn.commit()
        return {"ok": True, "submission": {"id": sub_id, "day": day, "link": link,
                                            "text": text, "filename": filename}}
    finally:
        conn.close()
