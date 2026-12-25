"""Shared business logic: roadmap generation/matching, today tasks, progress."""
import copy
import hashlib
import json
import re
from datetime import date, timedelta

from .db import (get_profile_row, get_roadmap, get_user_roadmap_slug, jdumps, jloads,
                 log_activity, now_iso, profile_to_dict, today_str)
from .groq import (_weeks_from_duration, build_template_roadmap, distinct_day,
                   resource_for_goal, slugify)
from .llm import ProviderAuthError, generate_roadmap_via_llm, llm_available
from .duration import extract_duration, parse_duration_weeks
from .search import clean_roadmap_links, enrich_roadmap_links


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


_STEM_MAP = {
    "science": "scien", "scientist": "scien", "scientific": "scien",
    "analysis": "analy", "analyst": "analy", "analytics": "analy",
    "development": "develop", "developer": "develop",
    "designer": "design", "engineering": "engineer",
    "marketer": "market", "marketing": "market",
    "manager": "manag", "management": "manag",
    "editor": "edit", "editing": "edit",
    "writer": "writ", "writing": "writ",
    "planner": "plan", "planning": "plan",
}


def _match_stem(word: str) -> str:
    w = (word or "").lower()
    if w in _STEM_MAP:
        return _STEM_MAP[w]
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def find_library_matches(conn, goal: str):
    """Fuzzy match: returns a list of (row, score) for library roadmaps that
    match the goal, best score first. Word-boundary + stem scoring only:
    plain substring matching made "Java Developer" match JavaScript
    ("java" inside "javascript") and "Data Science" tie with Data
    Analyst instead of Data Scientist."""
    g = normalize_goal(goal)
    if not g:
        return []
    rows = conn.execute(
        "SELECT * FROM roadmaps WHERE is_library = 1").fetchall()
    slug = slugify(g)
    for r in rows:
        if r["slug"] == slug:
            return [(r, 100)]
    generic = {"course", "learn", "learning", "become", "becoming"}
    goal_words = [_match_stem(w) for w in re.split(r"[^a-z0-9+#]+", g)
                  if len(w) > 2 and w not in generic]
    if not goal_words:
        return []
    scored = []
    for r in rows:
        hay_words = {_match_stem(w) for w in re.split(
            r"[^a-z0-9+#]+", f"{r['title']} {r['goal']}".lower())
            if len(w) > 2}
        slug_words = {_match_stem(w) for w in r["slug"].split("-")
                      if len(w) > 2}
        score = sum(1 for w in goal_words if w in hay_words)
        # The base (seeded) roadmap for a field beats a customised copy
        # of it as the customisation base.
        if slug_words and slug_words <= set(goal_words):
            score += 2
        if score >= max(1, (len(goal_words) + 1) // 2):
            scored.append((r, score))
    seen = {}
    for r, score in scored:
        if r["slug"] not in seen or score > seen[r["slug"]][1]:
            seen[r["slug"]] = (r, score)
    # Best score first; on a tie the earliest-seeded (base) roadmap wins.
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


def _norm_skills(skills):
    if isinstance(skills, str):
        skills = re.split(r",| and |&", skills)
    return sorted({re.sub(r"\s+", " ", str(x).strip().lower())
                   for x in (skills or []) if str(x).strip()
                   and str(x).strip().lower() != "none"})


def requirement_fingerprint(goal, level, duration, time_per_day,
                            skills=None, learning_style=None) -> dict:
    """The full requirement a roadmap was built for. A saved roadmap may
    be reused instantly ONLY when every part matches the asking user's
    profile — goal, level, weeks, daily time, known skills and
    learning style. Any difference means customise/build a new one."""
    return {
        "goal": normalize_goal(goal),
        "level": _norm_level(level),
        "weeks": _weeks_of(duration),
        "daily_minutes": _daily_minutes(time_per_day),
        "skills": _norm_skills(skills),
        "learning_style": (learning_style or "").strip().lower(),
    }


def _stamp_requirement(data: dict, profile: dict) -> dict:
    """Record the requirement on the roadmap being saved, so a later
    exact-match check can prove it was built for this profile."""
    fp = requirement_fingerprint(
        data.get("goal") or profile.get("goal"),
        data.get("level") or profile.get("level"),
        data.get("duration") or profile.get("duration"),
        profile.get("time_per_day") or data.get("time_per_day"),
        profile.get("skills"), profile.get("learning_style"))
    data["requirement"] = fp
    if profile.get("time_per_day"):
        data["time_per_day"] = profile["time_per_day"]
    data["skills"] = fp["skills"]
    if profile.get("learning_style"):
        data["learning_style"] = profile["learning_style"]
    return data


def _requirement_slug(data: dict, profile: dict, suffix: str) -> str:
    """Readable slug that can never collide across different
    requirements: two users with different hours/skills/style get
    different saved copies, never an overwrite of each other's."""
    fp = requirement_fingerprint(
        data.get("goal") or profile.get("goal"),
        data.get("level") or profile.get("level"),
        data.get("duration") or profile.get("duration"),
        profile.get("time_per_day") or data.get("time_per_day"),
        profile.get("skills"), profile.get("learning_style"))
    digest = hashlib.sha1(
        json.dumps(fp, sort_keys=True).encode()).hexdigest()[:8]
    daily_bit = (f" {profile['time_per_day']}"
                 if profile.get("time_per_day") else "")
    return slugify(
        f"{data.get('goal') or profile.get('goal') or data.get('title','')} "
        f"{data.get('level') or ''} {data.get('duration') or ''}"
        f"{daily_bit} {suffix} {digest}")


def find_exact_roadmap(conn, goal, level, duration, time_per_day,
                       skills=None, learning_style=None):
    """A saved library roadmap whose requirement is EXACTLY this one:
    same goal, level, weeks, daily study time, known skills and
    learning style. Only then may it be served instantly instead of
    running the model/customising — any difference builds a new copy
    for this user, so nobody gets a roadmap made for someone else's
    requirement. Saved roadmaps without a recorded daily time never
    exact-match, and a legacy copy with no recorded skills/style only
    matches a user who also has none recorded."""
    want = requirement_fingerprint(goal, level, duration, time_per_day,
                                   skills, learning_style)
    if not goal or want["daily_minutes"] is None or not want["weeks"]:
        return None
    rows = conn.execute(
        "SELECT * FROM roadmaps WHERE is_library = 1").fetchall()
    for r in rows:
        if normalize_goal(r["goal"] or "") != want["goal"]:
            continue
        if _norm_level(r["level"]) != want["level"]:
            continue
        if _weeks_of(r["duration"]) != want["weeks"]:
            continue
        if (r["total_days"] or 0) != want["weeks"] * 7:
            continue
        data = jloads(r["data"], {}) or {}
        saved = data.get("requirement") or {}
        if _daily_minutes(data.get("time_per_day")) != want["daily_minutes"] \
                and saved.get("daily_minutes") != want["daily_minutes"]:
            continue
        saved_skills = saved.get("skills")
        if saved_skills is None:
            saved_skills = _norm_skills(data.get("skills"))
            if not saved_skills and want["skills"]:
                continue  # unknown skills: cannot prove exact
        if _norm_skills(saved_skills) != want["skills"]:
            continue
        saved_style = (saved.get("learning_style")
                       or data.get("learning_style") or "").strip().lower()
        if saved_style != want["learning_style"]:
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


def _complete_days_for_topic(goal, topic, week_no, start_day, resource,
                             used=None):
    """7 complete, DISTINCT days (learn + video + links + assignment) for a
    topic — used when a customised roadmap needs extra weeks. Every day gets
    its own specific heading, material, video and assignment via distinct_day,
    so the added weeks are never the same 7 headings or the same video."""
    return [distinct_day(goal, topic, week_no, start_day + i, resource, used)
            for i in range(7)]


def customize_roadmap_for_profile(base_data: dict, profile: dict) -> dict:
    """Customise a saved/library roadmap to THIS user's requirement —
    never hand it over as-is when the requirement differs. Adjusts the
    goal/title, level and duration (weeks trimmed/extended), sizes the
    work to the daily time, turns known-skill days into advanced
    practice instead of re-teaching, and phrases assignments for the
    learning style. The result is stamped with the full requirement
    fingerprint and a collision-free slug, then saved as its own copy
    in the database. Full day content is kept — customising never
    drops a field."""
    data = copy.deepcopy(base_data)
    level = (profile.get("level") or data.get("level") or "Beginner").strip()
    duration = (profile.get("duration") or data.get("duration") or "2 months").strip()
    goal = (profile.get("goal") or data.get("goal") or "").strip()
    weeks = [w for m in data.get("months", []) for w in m.get("weeks", [])]
    target_weeks = _weeks_from_duration(duration)
    base_title = data.get("title", "")
    resource = resource_for_goal(goal or base_title)
    used_urls = set()
    for w in weeks:
        for d in w.get("days", []):
            if (d.get("video") or {}).get("url"):
                used_urls.add(d["video"]["url"])
            for l in d.get("links") or []:
                if l.get("url"):
                    used_urls.add(l["url"])

    if target_weeks < len(weeks):
        weeks = weeks[:target_weeks]
    elif target_weeks > len(weeks):
        extra_topics = [
            f"{goal or base_title} deep dive",
            f"{goal or base_title} real projects",
            f"{goal or base_title} advanced topics",
            f"{goal or base_title} best practices",
            f"{goal or base_title} capstone project",
            f"{goal or base_title} portfolio & review",
        ]
        for i in range(len(weeks), target_weeks):
            topic = extra_topics[(i - len(weeks)) % len(extra_topics)]
            weeks.append({"week": i + 1, "title": topic,
                          "days": _complete_days_for_topic(
                              goal or base_title, topic, i + 1, i * 7 + 1,
                              resource, used_urls)})

    # Re-number weeks and days so the roadmap stays sequential.
    day_no = 0
    for wi, w in enumerate(weeks):
        w["week"] = wi + 1
        for d in w.get("days", []):
            day_no += 1
            d["day"] = day_no

    # --- content customisation for this profile -------------------------
    known = _norm_skills(profile.get("skills"))
    style = (profile.get("learning_style") or "").strip().lower()
    daily = (profile.get("time_per_day") or "").strip()
    for w in weeks:
        for d in w.get("days", []):
            title_l = (d.get("title") or "").lower()
            learn_l = " ".join(d.get("learn") or []).lower()
            matched = [k for k in known
                       if re.search(r"(?<![a-z0-9])" + re.escape(k) +
                                    r"(?![a-z0-9])", f"{title_l} {learn_l}")]
            if matched and not any("already know" in str(x).lower()
                                   for x in d.get("learn") or []):
                d["learn"] = [f"You already know {matched[0]} — skip the "
                              "basics, focus on practice and gaps"] + \
                    list(d.get("learn") or [])
                if d.get("assignment") and not str(
                        d["assignment"]).startswith("Advanced practice"):
                    d["assignment"] = f"Advanced practice: {d['assignment']}"
            if style and d.get("assignment"):
                prefix = None
                if "video" in style:
                    prefix = "Watch the video first, then: "
                elif "read" in style:
                    prefix = "Read the links first, then: "
                elif "hands" in style or "project" in style:
                    prefix = "Hands-on: "
                if prefix and not str(d["assignment"]).startswith(prefix):
                    d["assignment"] = prefix + str(d["assignment"])
            if daily:
                d["study_time"] = daily

    data["months"] = _months_from_weeks(weeks)
    if goal:
        data["goal"] = goal
        # The roadmap is for the asking user's goal, not the base
        # copy's title ("Data Science" customised from the Data
        # Scientist base is titled Data Science).
        if normalize_goal(goal) != normalize_goal(base_title):
            data["title"] = goal.strip().title() \
                if goal.islower() or goal.isupper() else goal
    data["level"] = level
    data["duration"] = duration
    data["total_days"] = target_weeks * 7
    data["template"] = False
    _stamp_requirement(data, profile)
    data["slug"] = _requirement_slug(data, profile, "custom")
    notes = []
    if daily:
        notes.append(f"{daily} a day")
    if known:
        notes.append(f"already knows: {', '.join(known)}")
    if profile.get("learning_style"):
        notes.append(f"prefers {profile['learning_style']}")
    data["description"] = (
        f"A {duration} roadmap to become a {data.get('title', goal)}. "
        f"Customised for {level} level"
        + (f" ({'; '.join(notes)})" if notes else "")
        + ".")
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
           data=excluded.data, is_library=CASE WHEN roadmaps.is_library = 1 THEN 1 ELSE excluded.is_library END""",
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

    Flow: (0) an EXACT saved match (goal + level + weeks + daily time +
    known skills + learning style, all identical to this user's
    profile) is served instantly; (1) when a model/provider is actually
    available, the MODEL builds the roadmap from the user's own goal +
    profile — the prebuilt library never shadows a working model;
    (2) only when no provider is available (or the model call fails)
    fall back to the DB library: customise the closest related match
    to this requirement and SAVE the customised copy (never hand a
    saved roadmap over as-is for a different requirement);
    (3) with no related library match either, build the honest
    labelled template and save it. Every path runs live link search
    (Tavily) when a key is configured, so day links/videos match that
    day's topic instead of the prebuilt pool. AI-built and customised
    roadmaps join the library (is_library=1) with their requirement
    fingerprint, so the next identical requirement reuses them and a
    different one customises/builds its own; the template stays
    user-only."""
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
    # The requirement being built for is this request's goal/level/
    # duration on top of the saved profile (skills, daily time, style).
    profile["goal"] = goal
    profile["level"] = level

    # Step (0) — EXACT requirement already saved? Same goal + level +
    # weeks + daily study time in the DB -> serve it instantly, no
    # model run. ANY difference skips this and the model builds /
    # customises a new roadmap for this requirement (and saves it),
    # so a mismatched saved roadmap is never handed out.
    exact = find_exact_roadmap(conn, goal, level, duration,
                               profile.get("time_per_day"),
                               profile.get("skills"),
                               profile.get("learning_style"))
    if exact is not None:
        data = get_roadmap(conn, exact["slug"])
        _stamp_requirement(data, profile)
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
                    data, {"goal": goal, "duration": duration,
                           "level": level,
                           "time_per_day": profile.get("time_per_day"),
                           "skills": profile.get("skills"),
                           "learning_style": profile.get("learning_style")})
            # Unique, requirement-stamped slug: never overwrite the
            # seeded library roadmap or another user's copy — a
            # different daily time/skills/style gets its own saved
            # roadmap in the database beside the others.
            data["goal"] = goal
            data["level"] = level
            data["duration"] = duration
            _stamp_requirement(data, profile)
            data["slug"] = _requirement_slug(data, profile, "ai")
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
        # A related saved roadmap is the BASE, never the answer as-is:
        # customise it to this user's exact requirement (goal, level,
        # weeks, daily time, known skills, learning style), live-search
        # each day's links/video, and save the customised copy as a new
        # entry in the DB. Only a bilkul-identical requirement (step 0)
        # is served from the saved copy directly.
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

    # No related match and (no provider key, or the provider failed):
    # honest labelled template, saved under its own requirement slug
    # so another user's different-duration template never overwrites it.
    data = build_template_roadmap(goal, level, duration)
    data["goal"] = goal
    _stamp_requirement(data, profile)
    data["slug"] = _requirement_slug(data, profile, "template")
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
