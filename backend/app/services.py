"""Shared business logic: roadmap generation/matching, today tasks, progress."""
import copy
import re
from datetime import date, timedelta

from .db import (get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps, jloads,
                 log_activity, now_iso, profile_to_dict, today_str)
from .groq import _weeks_from_duration, build_template_roadmap, resource_for_goal, slugify
from .llm import ProviderAuthError, generate_roadmap_via_llm, llm_available


def normalize_goal(goal: str) -> str:
    return re.sub(r"\s+", " ", (goal or "").strip().lower())


def find_library_matches(conn, goal: str):
    """Fuzzy match: returns a list of (row, score) for library roadmaps that
    match the goal, best score first. Slug equality wins, then substring on
    title/goal, then distinctive-word scoring."""
    g = normalize_goal(goal)
    if not g:
        return []
    rows = conn.execute(
        "SELECT * FROM roadmaps WHERE is_library = 1").fetchall()
    slug = slugify(g)
    for r in rows:
        if r["slug"] == slug:
            return [(r, 100)]
    scored = []
    for r in rows:
        if r["slug"] in g or g in r["slug"]:
            scored.append((r, 50))
    words = [w for w in re.split(r"[^a-z0-9]+", g) if len(w) > 2]
    # Generic role words match nearly every roadmap — ignore them when scoring,
    # otherwise "Blockchain Developer" would wrongly match "Web Developer".
    GENERIC = {"developer", "engineer", "designer", "analyst", "scientist", "course"}
    distinctive = [w for w in words if w not in GENERIC]
    if distinctive:
        for r in rows:
            hay = f"{r['title']} {r['goal']}".lower()
            score = sum(1 for w in distinctive if w in hay)
            if score >= max(1, len(distinctive) // 2):
                scored.append((r, score))
    # Best score first; on a tie the earliest-seeded (base) roadmap wins.
    seen = {}
    for r, s in scored:
        if r["slug"] not in seen or s > seen[r["slug"]][1]:
            seen[r["slug"]] = (r, s)
    return sorted(seen.values(), key=lambda x: -x[1])


def find_library_match(conn, goal: str):
    """Best library match for a goal, or None."""
    matches = find_library_matches(conn, goal)
    return matches[0][0] if matches else None


def _norm_level(level):
    return (level or "").strip().lower()


def _weeks_of(duration):
    return _weeks_from_duration(duration) if duration else None


def profile_matches_roadmap(profile: dict, roadmap_row) -> bool:
    """Does a library roadmap fit the user's profile? Level and duration
    decide (they change the roadmap's shape). Time per day and known skills
    are recorded in a customised copy but do not change the week structure."""
    level = _norm_level(profile.get("level"))
    if level and _norm_level(roadmap_row["level"]) and level != _norm_level(roadmap_row["level"]):
        return False
    weeks = _weeks_of(profile.get("duration"))
    if weeks and _weeks_of(roadmap_row["duration"]) and weeks != _weeks_of(roadmap_row["duration"]):
        return False
    return True


def _months_from_weeks(weeks):
    months = []
    for wi, w in enumerate(weeks):
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(w)
    return months


def _complete_days_for_topic(topic, start_day, resource):
    """7 complete days (learn + video + links + assignment) for a topic —
    used when a customised roadmap needs extra weeks."""
    patterns = [
        ("Introduction to {t}", ["What {t} is and why it matters", "Key terms and overview"],
         "Read the introduction and write a short summary in your own words."),
        ("{t} — core concepts", ["Main ideas", "How the pieces fit together"],
         "Practise the core concepts with a small exercise."),
        ("{t} — hands-on practice", ["Worked examples", "Try it yourself"],
         "Complete the practice exercises for today."),
        ("Build with {t}", ["Apply what you learned", "Build a small example"],
         "Build a small example using today's topic."),
        ("{t} — common patterns", ["Patterns to recognise", "Mistakes to avoid"],
         "Review the patterns and note the common mistakes."),
        ("Mini project: {t}", ["Plan a small project", "Build it step by step"],
         "Build a mini project on today's topic and save it."),
        ("Review & recap: {t}", ["What you learned", "What is still unclear"],
         "Write a short recap of the week and list questions to revisit."),
    ]
    days = []
    for i, (title_tpl, learn, assignment) in enumerate(patterns):
        days.append({
            "day": start_day + i,
            "title": title_tpl.format(t=topic),
            "learn": [l.format(t=topic) for l in learn],
            "video": copy.deepcopy(resource["video"]),
            "links": copy.deepcopy(resource["links"]),
            "assignment": assignment,
            "detail": True,
        })
    return days


def customize_roadmap_for_profile(base_data: dict, profile: dict) -> dict:
    """Customise a library roadmap to the user's profile, using the DB
    version as the base. Adjusts the level, the duration (weeks are trimmed
    or extended), and records the time per day and skills already known.
    The full day content (video, links, assignment) is kept — customising
    never drops a field. Returns the customised roadmap dict (new slug)."""
    data = copy.deepcopy(base_data)
    level = (profile.get("level") or data.get("level") or "Beginner").strip()
    duration = (profile.get("duration") or data.get("duration") or "2 months").strip()
    weeks = [w for m in data.get("months", []) for w in m.get("weeks", [])]
    target_weeks = _weeks_from_duration(duration)
    base_title = data.get("title", "")
    resource = resource_for_goal(data.get("goal") or base_title)

    if target_weeks < len(weeks):
        weeks = weeks[:target_weeks]
    elif target_weeks > len(weeks):
        extra_topics = [
            f"{base_title} deep dive", f"{base_title} real projects",
            f"{base_title} advanced topics", f"{base_title} best practices",
            f"{base_title} capstone project", f"{base_title} portfolio & review",
        ]
        for i in range(len(weeks), target_weeks):
            topic = extra_topics[(i - len(weeks)) % len(extra_topics)]
            weeks.append({"week": i + 1, "title": topic,
                          "days": _complete_days_for_topic(topic, i * 7 + 1, resource)})

    # Re-number weeks and days so the roadmap stays sequential.
    day_no = 0
    for wi, w in enumerate(weeks):
        w["week"] = wi + 1
        for d in w.get("days", []):
            day_no += 1
            d["day"] = day_no

    data["months"] = _months_from_weeks(weeks)
    data["level"] = level
    data["duration"] = duration
    data["total_days"] = target_weeks * 7
    data["template"] = False
    data["slug"] = slugify(f"{data.get('slug', base_title)} {level} {duration}")
    notes = []
    if profile.get("time_per_day"):
        notes.append(f"{profile['time_per_day']} a day")
    if profile.get("skills"):
        known = profile["skills"]
        if isinstance(known, list):
            known = ", ".join(known)
        notes.append(f"already knows: {known}")
    if profile.get("learning_style"):
        notes.append(f"prefers {profile['learning_style']}")
    data["description"] = (
        (data.get("description") or f"A {duration} roadmap to become a {base_title}.")
        + f" Customised for {level} level"
        + (f" ({'; '.join(notes)})" if notes else "")
        + "."
    )
    return data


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
           data=excluded.data, is_library=excluded.is_library""",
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
    """Returns (status, roadmap_dict). status is 'ready' or 'template'.

    Flow: (1) find the closest roadmap in the DB library for the goal;
    (2) if one fits the profile, serve it; (3) if it does not fit the
    profile, customise it to the profile (level, duration, pace, known
    skills) from the DB version as the base and SAVE the customised version
    as a new entry in the DB; (4) if no roadmap is in the DB for that goal,
    build a new one (LLM when a provider key is set, else the template) and
    SAVE it to the DB. AI-built and customised roadmaps join the library
    (is_library=1) so they are reused; the template stays user-only."""
    profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
    goal = (goal or profile.get("goal") or "").strip()
    level = profile.get("level") or "Beginner"
    duration = profile.get("duration") or "2 months"
    if not goal:
        goal = "Web Developer"

    matches = find_library_matches(conn, goal)
    if matches:
        # Prefer a library roadmap that already fits this profile.
        for row, _score in matches:
            if profile_matches_roadmap(profile, row):
                attach_roadmap(conn, user_id, row["slug"])
                log_activity(conn, user_id, "roadmap_generated",
                             f"Library roadmap served: {row['title']}")
                conn.commit()
                return "ready", get_roadmap(conn, row["slug"])
        # None fits the profile: customise the best match and save the
        # customised version as a NEW entry in the DB.
        base = matches[0][0]
        base_data = get_roadmap(conn, base["slug"])
        data = customize_roadmap_for_profile(base_data, profile)
        save_roadmap_row(conn, data, 1, f"user:{user_id}")
        attach_roadmap(conn, user_id, data["slug"])
        log_activity(conn, user_id, "roadmap_generated",
                     f"Library roadmap customised to profile: {data['title']} ({level}, {duration})")
        conn.commit()
        return "ready", get_roadmap(conn, data["slug"])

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
            save_roadmap_row(conn, data, 1, f"user:{user_id}")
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
