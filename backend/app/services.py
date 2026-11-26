"""Shared business logic: roadmap generation/matching, today tasks, progress."""
import re
from datetime import date, timedelta

from .db import (get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps, jloads,
                 log_activity, now_iso, profile_to_dict, today_str)
from .groq import build_template_roadmap, slugify
from .llm import ProviderAuthError, generate_roadmap_via_llm, llm_available


def normalize_goal(goal: str) -> str:
    return re.sub(r"\s+", " ", (goal or "").strip().lower())


def find_library_match(conn, goal: str):
    """Fuzzy match: slug equality, then substring on title/goal."""
    g = normalize_goal(goal)
    if not g:
        return None
    rows = conn.execute(
        "SELECT * FROM roadmaps WHERE is_library = 1").fetchall()
    slug = slugify(g)
    for r in rows:
        if r["slug"] == slug:
            return r
    for r in rows:
        if r["slug"] in g or g in r["slug"]:
            return r
    words = [w for w in re.split(r"[^a-z0-9]+", g) if len(w) > 2]
    # Generic role words match nearly every roadmap — ignore them when scoring,
    # otherwise "Blockchain Developer" would wrongly match "Web Developer".
    GENERIC = {"developer", "engineer", "designer", "analyst", "scientist", "course"}
    distinctive = [w for w in words if w not in GENERIC]
    if not distinctive:
        return None
    best, best_score = None, 0
    for r in rows:
        hay = f"{r['title']} {r['goal']}".lower()
        score = sum(1 for w in distinctive if w in hay)
        if score > best_score:
            best, best_score = r, score
    if best and best_score >= max(1, len(distinctive) // 2):
        return best
    return None


def save_roadmap_row(conn, data: dict, is_library: int, created_by: str):
    desc = data.get("description") or (
        f"A {data.get('duration', '')} roadmap to become a {data.get('title', '')}."
    )
    conn.execute(
        """INSERT INTO roadmaps (slug, title, goal, level, duration, total_days,
           description, data, is_library, times_used, created_by, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
           ON CONFLICT(slug) DO UPDATE SET title=excluded.title, goal=excluded.goal,
           level=excluded.level, duration=excluded.duration,
           total_days=excluded.total_days, description=excluded.description,
           data=excluded.data""",
        (data["slug"], data["title"], data.get("goal"), data.get("level"),
         data.get("duration"), data.get("total_days", 0), desc, jdumps(data),
         is_library, created_by, now_iso()),
    )


def attach_roadmap(conn, user_id: int, slug: str):
    conn.execute(
        """INSERT INTO user_roadmaps (user_id, roadmap_slug, current_day, started_at)
           VALUES (?, ?, 2, ?)
           ON CONFLICT(user_id) DO UPDATE SET roadmap_slug=excluded.roadmap_slug,
           current_day=2, started_at=excluded.started_at""",
        (user_id, slug, now_iso()),
    )
    conn.execute("UPDATE roadmaps SET times_used = times_used + 1 WHERE slug = ?", (slug,))


async def generate_roadmap_for_user(conn, user_id: int, goal: str):
    """Returns (status, roadmap_dict). status is 'ready' or 'template'."""
    profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
    goal = (goal or profile.get("goal") or "").strip()
    level = profile.get("level") or "Beginner"
    duration = profile.get("duration") or "2 months"
    if not goal:
        goal = "Web Developer"

    match = find_library_match(conn, goal)
    if match:
        attach_roadmap(conn, user_id, match["slug"])
        log_activity(conn, user_id, "roadmap_generated",
                     f"Library roadmap served: {match['title']}")
        conn.commit()
        return "ready", get_roadmap(conn, match["slug"])

    if llm_available(conn):
        try:
            data = await generate_roadmap_via_llm(conn, goal, level, duration)
        except ProviderAuthError:
            # The active provider rejected its key: it is already marked
            # down in the admin panel. Fall through to the template.
            data = None
        except Exception:
            data = None
        if data:
            save_roadmap_row(conn, data, 0, f"user:{user_id}")
            attach_roadmap(conn, user_id, data["slug"])
            log_activity(conn, user_id, "roadmap_generated",
                         f"AI roadmap generated: {data['title']}")
            conn.commit()
            return "ready", get_roadmap(conn, data["slug"])

    # No match and (no provider key, or the provider failed): honest
    # labelled template.
    data = build_template_roadmap(goal, level, duration)
    save_roadmap_row(conn, data, 0, f"user:{user_id}")
    attach_roadmap(conn, user_id, data["slug"])
    log_activity(conn, user_id, "roadmap_generated",
                 f"Template roadmap served: {data['title']}")
    conn.commit()
    return "template", get_roadmap(conn, data["slug"])


# ---- today tasks -----------------------------------------------------------

DEFAULT_DAY2 = {
    "day": 2, "title": "HTML tags & elements",
    "learn": ["Headings, paragraphs, links & images",
              "Lists — ordered & unordered",
              "Semantic tags — header, nav, main, footer"],
    "video": {"title": "HTML Crash Course", "source": "Traversy Media",
              "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
    "links": [{"label": "MDN — HTML elements reference",
               "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
              {"label": "W3Schools — HTML Tutorial",
               "url": "https://www.w3schools.com/html/"}],
    "assignment": "Build a simple page with a heading, a paragraph, an image and a link.",
    "detail": True,
}


def find_day_entry(roadmap: dict, day_no: int):
    for m in roadmap.get("months", []):
        for w in m.get("weeks", []):
            for d in w.get("days", []):
                if d.get("day") == day_no:
                    return d
    return None


def get_current_day(conn, user_id: int):
    row = get_user_roadmap_slug(conn, user_id)
    if row:
        return row["roadmap_slug"], row["current_day"]
    return None, 2


def task_done_map(conn, user_id: int, day_no: int):
    rows = conn.execute(
        "SELECT kind, done FROM tasks WHERE user_id = ? AND day = ?",
        (user_id, day_no)).fetchall()
    return {r["kind"]: bool(r["done"]) for r in rows}


def build_today(conn, user_id: int):
    slug, day_no = get_current_day(conn, user_id)
    roadmap = get_roadmap(conn, slug) if slug else None
    entry = find_day_entry(roadmap, day_no) if roadmap else None
    if entry is None:
        entry = DEFAULT_DAY2
        day_no = 2
    done_map = task_done_map(conn, user_id, day_no)
    video = entry.get("video") or {}
    links = entry.get("links") or []
    tasks = [
        {"id": f"{day_no}-watch", "kind": "watch",
         "title": f"Watch: {video.get('title') or entry['title']}",
         "done": done_map.get("watch", False), "day": day_no},
        {"id": f"{day_no}-read", "kind": "read",
         "title": f"Read: {links[0]['label'] if links else entry['title']}",
         "done": done_map.get("read", False), "day": day_no},
        {"id": f"{day_no}-assignment", "kind": "assignment",
         "title": entry.get("assignment") or f"Practice: {entry['title']}",
         "done": done_map.get("assignment", False), "day": day_no},
    ]
    assignment = {"day": day_no, "title": entry.get("assignment") or entry["title"],
                  "description": "; ".join(entry.get("learn") or []) or entry["title"]}
    return {"day": day_no, "date": today_str(), "tasks": tasks,
            "assignment": assignment, "roadmap_slug": slug,
            "day_title": entry["title"], "video": video or None, "links": links}


# ---- progress --------------------------------------------------------------

def _done_days_all(conn, user_id: int):
    days = set()
    for r in conn.execute("SELECT days_done FROM progress WHERE user_id = ?", (user_id,)):
        days.update(jloads(r["days_done"], []))
    return days


def compute_progress(conn, user_id: int):
    slug, current_day = get_current_day(conn, user_id)
    roadmap = get_roadmap(conn, slug) if slug else None
    total_days = roadmap["total_days"] if roadmap else 56
    done_days = _done_days_all(conn, user_id)
    percent = round(len(done_days) / total_days * 100) if total_days else 0

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    week_days = []
    minutes_week = 0
    for i in range(7):
        d = monday + timedelta(days=i)
        row = conn.execute(
            "SELECT minutes, days_done FROM progress WHERE user_id = ? AND date = ?",
            (user_id, d.isoformat())).fetchone()
        done = bool(row and jloads(row["days_done"], []))
        week_days.append({"day": d.strftime("%a"), "done": done})
        if row:
            minutes_week += row["minutes"]

    today_row = conn.execute(
        "SELECT days_done FROM progress WHERE user_id = ? AND date = ?",
        (user_id, today.isoformat())).fetchone()
    today_done = len(jloads(today_row["days_done"], [])) if today_row else 0
    # streak: consecutive days (ending today or yesterday) with any done day
    streak = 0
    d = today
    while True:
        row = conn.execute(
            "SELECT days_done FROM progress WHERE user_id = ? AND date = ?",
            (user_id, d.isoformat())).fetchone()
        if row and jloads(row["days_done"], []):
            streak += 1
            d -= timedelta(days=1)
        elif d == today:
            d -= timedelta(days=1)
            continue
        else:
            break

    tasks_today = task_done_map(conn, user_id, current_day)
    return {
        "today_done": sum(1 for v in tasks_today.values() if v),
        "today_total": 3,
        "streak": streak,
        "time_this_week_minutes": minutes_week,
        "week_days": week_days,
        "percent": percent,
        "current_day": current_day,
        "total_days": total_days,
        "days_done_count": len(done_days),
    }
