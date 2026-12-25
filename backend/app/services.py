"""Shared business logic: roadmap generation/matching, today tasks, progress."""
import copy
import re
from datetime import date, timedelta

from .db import (get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps, jloads,
                 log_activity, now_iso, profile_to_dict, today_str)
from .groq import (_weeks_from_duration, build_template_roadmap, distinct_day,
                   resource_for_goal, slugify)
from .llm import ProviderAuthError, generate_roadmap_via_llm, llm_available
from .duration import extract_duration, parse_duration_weeks
from .search import clean_roadmap_links, enrich_roadmap_links, tavily_configured


def normalize_goal(goal: str) -> str:
    return re.sub(r"\s+", " ", (goal or "").strip().lower())


def _ml_library_matches(conn, goal: str):
    """Our own trained ML matcher, tried FIRST.

    Returns [(row, 100)] when the model confidently matches the goal to
    a library roadmap, else []. The model is a TF-IDF matcher trained on
    ~243,000 goal phrasings generated from the 34 library roadmaps
    (backend/app/ml_training_data.json) — pure stdlib, no API, no tokens.
    It only answers when its confidence is at least the threshold baked
    into the model; anything weaker returns [] here and the caller falls
    back to the rule-based find_library_matches() below, which is
    unchanged. A missing or corrupt model file also just returns [] —
    the matcher never breaks a request."""
    try:
        from .ml_matcher import match_goal
        result = match_goal(goal)
    except Exception:
        return []
    if not result:
        return []
    slug, _confidence = result
    row = conn.execute(
        "SELECT * FROM roadmaps WHERE slug = ? AND is_library = 1",
        (slug,)).fetchone()
    if row is None:
        return []
    return [(row, 100)]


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
    return parse_duration_weeks(duration)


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


def _daily_minutes(value):
    """'2 hours' / '30 minutes' / '1.5 hrs' -> minutes (float), or None.
    A range ('1-2 hours') is not an exact requirement -> None."""
    t = str(value or "").strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)", t)
    if not m:
        return None
    n = float(m.group(1))
    return n if m.group(2).startswith("min") else n * 60


def find_exact_roadmap(conn, goal, level, duration, time_per_day):
    """A saved library roadmap whose requirement is EXACTLY this one:
    same goal, same level, same weeks, same daily study time. Only
    then may it be served instantly instead of running the model —
    any difference means the model builds/customises a new one, so a
    user never gets a roadmap made for someone else's requirement.
    Saved roadmaps without a recorded daily time never exact-match."""
    want_daily = _daily_minutes(time_per_day)
    want_weeks = _weeks_of(duration)
    if not goal or want_daily is None or not want_weeks:
        return None
    rows = conn.execute(
        "SELECT * FROM roadmaps WHERE is_library = 1").fetchall()
    for r in rows:
        if normalize_goal(r["goal"] or "") != normalize_goal(goal):
            continue
        if _norm_level(r["level"]) != _norm_level(level):
            continue
        if _weeks_of(r["duration"]) != want_weeks:
            continue
        if (r["total_days"] or 0) != want_weeks * 7:
            continue
        data = jloads(r["data"], {}) or {}
        if _daily_minutes(data.get("time_per_day")) != want_daily:
            continue
        return r
    return None


def _months_from_weeks(weeks):
    months = []
    for wi, w in enumerate(weeks):
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(w)
    return months


def _complete_days_for_topic(goal, topic, week_no, start_day, resource):
    """7 complete, DISTINCT days (learn + video + links + assignment) for a
    topic — used when a customised roadmap needs extra weeks. Every day gets
    its own specific heading, material, video and assignment via distinct_day,
    so the added weeks are never the same 7 headings or the same video."""
    return [distinct_day(goal, topic, week_no, start_day + i, resource)
            for i in range(7)]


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
                          "days": _complete_days_for_topic(
                              data.get("goal") or base_title, topic, i + 1, i * 7 + 1, resource)})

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
    if profile.get("time_per_day"):
        # Recorded so an exact-requirement request later (same goal,
        # level, weeks AND daily time) can reuse this copy instantly,
        # and a different daily time never overwrites it.
        data["time_per_day"] = profile["time_per_day"]
    daily_bit = f" {profile['time_per_day']}" if profile.get("time_per_day") else ""
    data["slug"] = slugify(
        f"{data.get('slug', base_title)} {level} {duration}{daily_bit}")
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
    # A new roadmap always starts on Day 1 — no day is ever pre-completed.
    # (It used to start on Day 2, so Day 1 looked finished by itself.)
    # Switching to a DIFFERENT roadmap resets day progress: tasks/progress
    # are day-number based, so carrying them over would mark the new
    # roadmap's days done and inflate percent. Re-attaching the same
    # roadmap (exact reuse) keeps progress.
    existing = conn.execute(
        "SELECT roadmap_slug FROM user_roadmaps WHERE user_id = ?",
        (user_id,)).fetchone()
    if existing and existing["roadmap_slug"] != slug:
        conn.execute("DELETE FROM tasks WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM progress WHERE user_id = ?", (user_id,))
    conn.execute(
        """INSERT INTO user_roadmaps (user_id, roadmap_slug, current_day, started_at)
           VALUES (?, ?, 1, ?)
           ON CONFLICT(user_id) DO UPDATE SET roadmap_slug=excluded.roadmap_slug,
           current_day=1, started_at=excluded.started_at""",
        (user_id, slug, now_iso()),
    )
    conn.execute("UPDATE roadmaps SET times_used = times_used + 1 WHERE slug = ?", (slug,))


async def generate_roadmap_for_user(conn, user_id: int, goal: str, duration: str = None, provider_id: str = None):
    """Returns (status, roadmap_dict). status is 'ready' or 'template'.

    Flow: (0) an EXACT saved match (goal + level + weeks + daily time)
    is served instantly; (1) when a model/provider is actually available, the MODEL
    builds the roadmap from the user's own goal + profile (level,
    duration, pace, known skills) — the prebuilt library never shadows
    a working model; (2) only when no provider is available (or the
    model call fails) fall back to the DB library: serve a fitting
    match, else customise the closest match to the profile and SAVE it;
    (3) with no library match either, serve the honest labelled
    template. Every path runs live link search (Tavily) when a key is
    configured, so day links/videos match that day's topic instead of
    the prebuilt pool. AI-built and customised roadmaps join the
    library (is_library=1); the template stays user-only."""
    profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
    goal = (goal or profile.get("goal") or "").strip()
    level = profile.get("level") or "Beginner"
    # A timeframe stated in THIS request ("make my roadmap in 3 months")
    # beats the stored profile duration and is saved back to the profile,
    # so the roadmap is exactly as long as the user asked — never a
    # silent 2-month/8-week default. Default applies only when no
    # timeframe is stated anywhere.
    asked = extract_duration(duration) if duration else None
    if asked:
        duration = asked
        profile["duration"] = asked
        from .db import upsert_profile
        upsert_profile(conn, user_id, {"duration": asked})
    else:
        duration = extract_duration(profile.get("duration")) or profile.get("duration") or "2 months"
        profile["duration"] = duration
    if not goal:
        goal = "Web Developer"

    # Step (0) — EXACT requirement already saved? Same goal + level +
    # weeks + daily study time in the DB -> serve it instantly, no
    # model run. ANY difference skips this and the model builds /
    # customises a new roadmap for this requirement (and saves it),
    # so a mismatched saved roadmap is never handed out.
    exact = find_exact_roadmap(conn, goal, level, duration,
                               profile.get("time_per_day"))
    if exact is not None:
        data = get_roadmap(conn, exact["slug"])
        await enrich_roadmap_links(conn, data, goal)
        save_roadmap_row(conn, data, 1, exact["created_by"] or f"user:{user_id}")
        attach_roadmap(conn, user_id, data["slug"])
        log_activity(conn, user_id, "roadmap_generated",
                     f"Exact saved roadmap reused: {data['title']}")
        conn.commit()
        return "ready", get_roadmap(conn, data["slug"])

    # Step (1) — the MODEL builds it. When a provider is available
    # (Groq/Gemini/Claude key, or the Hunar Model server), the roadmap
    # is generated from THIS user's goal and profile. The prebuilt
    # library used to run first, so for every common goal the model
    # never even saw the request and the same seeded topics/pool links
    # came back every time. Library is now only the fallback for
    # "no provider / model call failed" (e.g. Hunar Model server not
    # running yet, or a rejected key — already marked down in admin).
    if llm_available(conn, provider_id):
        try:
            data = await generate_roadmap_via_llm(
                conn, goal, level, duration, provider_id=provider_id,
                profile=profile)
        except ProviderAuthError:
            data = None
        except Exception:
            data = None
        if data:
            # The model may return its habitual 8 weeks whatever was
            # asked — rescale (trim/extend weeks) to the asked duration.
            got_weeks = sum(len(m.get("weeks", [])) for m in data.get("months", []))
            if got_weeks != _weeks_from_duration(duration):
                data = customize_roadmap_for_profile(
                    data, {"duration": duration, "level": level,
                           "time_per_day": profile.get("time_per_day"),
                           "skills": profile.get("skills")})
            # Unique slug: never overwrite the seeded library roadmap
            # for this goal — the AI version joins the library beside
            # it. Daily time is part of the requirement, so a different
            # daily time gets its own saved copy instead of overwriting.
            if profile.get("time_per_day"):
                data["time_per_day"] = profile["time_per_day"]
            daily_bit = (f" {profile['time_per_day']}"
                         if profile.get("time_per_day") else "")
            data["slug"] = slugify(f"{goal} {level} {duration}{daily_bit} ai")
            await enrich_roadmap_links(conn, data, goal)
            save_roadmap_row(conn, data, 1, f"user:{user_id}")
            attach_roadmap(conn, user_id, data["slug"])
            log_activity(conn, user_id, "roadmap_generated",
                         f"AI roadmap generated: {data['title']}")
            conn.commit()
            return "ready", get_roadmap(conn, data["slug"])

    # Step (2) — library fallback (no working model). Our own trained
    # ML matcher goes first; otherwise the rule-based matcher.
    matches = _ml_library_matches(conn, goal)
    if not matches:
        matches = find_library_matches(conn, goal)
    if matches:
        # Prefer a library roadmap that already fits this profile —
        # but only serve it AS-IS when live search is not configured.
        # With a Tavily key, serving as-is would skip live search and
        # hand back the prebuilt pool links/videos, so go through the
        # customise+enrich path below instead.
        if not tavily_configured(conn):
            for row, _score in matches:
                if profile_matches_roadmap(profile, row):
                    attach_roadmap(conn, user_id, row["slug"])
                    log_activity(conn, user_id, "roadmap_generated",
                                 f"Library roadmap served: {row['title']}")
                    conn.commit()
                    return "ready", get_roadmap(conn, row["slug"])
        # Customise the best match to the profile, live-search each
        # day's links/video, and save as a NEW entry in the DB.
        base = matches[0][0]
        base_data = get_roadmap(conn, base["slug"])
        data = customize_roadmap_for_profile(base_data, profile)
        await enrich_roadmap_links(conn, data, goal)
        save_roadmap_row(conn, data, 1, f"user:{user_id}")
        attach_roadmap(conn, user_id, data["slug"])
        log_activity(conn, user_id, "roadmap_generated",
                     f"Library roadmap customised to profile: {data['title']} ({level}, {duration})")
        conn.commit()
        return "ready", get_roadmap(conn, data["slug"])

    # No match and (no provider key, or the provider failed): honest
    # labelled template.
    data = build_template_roadmap(goal, level, duration)
    await enrich_roadmap_links(conn, data, goal)
    save_roadmap_row(conn, data, 0, f"user:{user_id}")
    attach_roadmap(conn, user_id, data["slug"])
    log_activity(conn, user_id, "roadmap_generated",
                 f"Template roadmap served: {data['title']}")
    conn.commit()
    return "template", get_roadmap(conn, data["slug"])


# ---- today tasks -----------------------------------------------------------

DEFAULT_DAY1 = {
    "day": 1, "title": "What is HTML?",
    "learn": ["What HTML is and what it does", "How web pages are structured",
              "Your first HTML file"],
    "video": {"title": "HTML Crash Course", "source": "Traversy Media",
              "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
    "links": [{"label": "MDN — HTML elements reference",
               "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
              {"label": "W3Schools — HTML Tutorial",
               "url": "https://www.w3schools.com/html/"}],
    "assignment": "Create your first HTML file with a heading and a paragraph.",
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
    return None, 1


def advance_current_day(conn, user_id: int):
    """Move current_day to the first day not yet done (capped at the
    roadmap length). Called whenever a day is completed or reopened —
    without this current_day stayed 1 forever and Tasks never moved
    past Day 1."""
    slug, _ = get_current_day(conn, user_id)
    if not slug:
        return 1
    roadmap = get_roadmap(conn, slug)
    total = (roadmap or {}).get("total_days") or 0
    if not total:
        return 1
    done = _done_days_all(conn, user_id)
    current = next((d for d in range(1, total + 1) if d not in done), total)
    conn.execute("UPDATE user_roadmaps SET current_day = ? WHERE user_id = ?",
                 (current, user_id))
    return current


def task_done_map(conn, user_id: int, day_no: int):
    rows = conn.execute(
        "SELECT kind, done FROM tasks WHERE user_id = ? AND day = ?",
        (user_id, day_no)).fetchall()
    return {r["kind"]: bool(r["done"]) for r in rows}


def build_today(conn, user_id: int):
    slug, day_no = get_current_day(conn, user_id)
    roadmap = get_roadmap(conn, slug) if slug else None
    if roadmap:
        clean_roadmap_links(roadmap)
    entry = find_day_entry(roadmap, day_no) if roadmap else None
    if entry is None:
        # No roadmap yet (brand-new account): show NOTHING fake. No default
        # Day 1 tasks, no pre-done day — the user starts empty and their
        # real roadmap starts on Day 1 when they generate one.
        return {"day": 0, "date": today_str(), "tasks": [],
                "assignment": None, "roadmap_slug": None,
                "day_title": None, "video": None, "links": []}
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
    # No roadmap yet -> no fake totals. A new account is empty: 0 of 0.
    total_days = roadmap["total_days"] if roadmap else 0
    if not roadmap:
        current_day = 0
    done_days = {d for d in _done_days_all(conn, user_id)
                 if 1 <= d <= total_days} if total_days else set()
    percent = min(100, round(len(done_days) / total_days * 100)) if total_days else 0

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
        "today_done": sum(1 for v in tasks_today.values() if v) if roadmap else 0,
        "today_total": 3 if roadmap else 0,
        "streak": streak,
        "time_this_week_minutes": minutes_week,
        "week_days": week_days,
        "percent": percent,
        "current_day": current_day,
        "total_days": total_days,
        "days_done_count": len(done_days),
        # The actual done days, so the Roadmap page can show real progress
        # instead of a locally guessed list (Day 1 used to be pre-checked).
        "days_done": sorted(done_days),
    }
