"""Groq client (OpenAI-compatible endpoint) + honest template fallback.

Never hardcodes a key: GROQ_API_KEY comes from the environment only.
Template roadmaps are clearly labelled template=true and are never
presented as AI-generated.
"""
import json
import os
import re

import httpx

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"

# Real public resources only. Anything we are not sure about gets url=None.
TRUSTED_LINKS = {
    "mdn": {"label": "MDN Web Docs", "url": "https://developer.mozilla.org"},
    "w3schools": {"label": "W3Schools", "url": "https://www.w3schools.com"},
    "freecodecamp": {"label": "freeCodeCamp", "url": "https://www.freecodecamp.org"},
    "traversy": {"label": "Traversy Media (YouTube)",
                 "url": "https://www.youtube.com/@TraversyMedia"},
}


def groq_key_set() -> bool:
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


async def groq_chat(messages, model=GROQ_MODEL, timeout=120.0):
    """One Groq chat completion. Returns (text, latency_ms) or raises."""
    import time
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GROQ_API_KEY not set")
    started = time.monotonic()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "temperature": 0.3},
        )
    latency_ms = int((time.monotonic() - started) * 1000)
    if resp.status_code != 200:
        raise RuntimeError(f"Groq HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    text = data["choices"][0]["message"]["content"]
    return text, latency_ms


def _weeks_from_duration(duration):
    if not duration:
        return 8
    m = re.search(r"(\d+)\s*month", duration.lower())
    if m:
        return int(m.group(1)) * 4
    m = re.search(r"(\d+)\s*week", duration.lower())
    if m:
        return int(m.group(1))
    return 8


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "roadmap"


def build_template_roadmap(goal, level="Beginner", duration="2 months"):
    """Generic, clearly-labelled template roadmap for a goal with no library
    match and no LLM key. Week 1 has full day detail; later weeks have day
    titles + assignments (detail=false) — no invented filler."""
    weeks_n = _weeks_from_duration(duration)
    goal_title = (goal or "General").strip().title()
    topics = [
        f"{goal_title} foundations",
        f"{goal_title} core concepts",
        f"{goal_title} tools & setup",
        f"{goal_title} hands-on practice",
        f"{goal_title} intermediate skills",
        f"{goal_title} real projects",
        f"{goal_title} advanced topics",
        f"{goal_title} portfolio & review",
        f"{goal_title} deep dive",
        f"{goal_title} best practices",
        f"{goal_title} capstone project",
        f"{goal_title} final review",
    ]
    day_patterns = [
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
        ("Review & recap: {t}", ["What you learned this week", "What is still unclear"],
         "Write a short recap of the week and list questions to revisit."),
    ]
    months = []
    day = 0
    for wi in range(weeks_n):
        topic = topics[wi % len(topics)]
        days = []
        for di in range(7):
            day += 1
            title_tpl, learn, assignment = day_patterns[di]
            title = title_tpl.format(t=topic)
            days.append({
                "day": day,
                "title": title,
                "learn": [l.format(t=topic) for l in learn],
                "video": None,
                "links": [{"label": "MDN Web Docs", "url": "https://developer.mozilla.org"}]
                if wi == 0 and di == 0 else [],
                "assignment": assignment,
                "detail": (wi == 0),
            })
        week = {"week": wi + 1, "title": topic, "days": days}
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(week)
    return {
        "slug": slugify(goal),
        "title": goal_title,
        "goal": goal,
        "level": level or "Beginner",
        "duration": duration or "2 months",
        "total_days": weeks_n * 7,
        "template": True,
        "months": months,
    }


async def generate_roadmap_via_groq(goal, level="Beginner", duration="2 months"):
    """Ask Groq for a structured roadmap JSON. Returns dict or None on failure."""
    weeks_n = _weeks_from_duration(duration)
    prompt = (
        f"Create a complete learning roadmap for a {level} learner who wants to become "
        f"a {goal} in {duration} ({weeks_n} weeks). Reply with ONLY valid JSON, no markdown, "
        "no extra text, matching this exact shape:\n"
        '{"title": "...", "months": [{"title": "Month 1", "weeks": [{"week": 1, "title": "...", '
        '"days": [{"day": 1, "title": "...", "learn": ["...", "..."], '
        '"video": {"title": "...", "source": "...", "duration": "...", "url": null}, '
        '"links": [{"label": "...", "url": null}], "assignment": "...", "detail": true}]}]}]}'
        "\nRules: week 1 must have full day-level detail for all 7 days (detail true). "
        "Later weeks: give day titles and an assignment for each day, detail false. "
        "Use real public URLs only where you are certain (developer.mozilla.org, "
        "w3schools.com, freecodecamp.org, youtube.com/@TraversyMedia); otherwise set url to null. "
        "Keep steps in plain, easy language."
    )
    text, _ = await groq_chat([{"role": "user", "content": prompt}])
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    data = json.loads(cleaned)
    months = data.get("months") or []
    if not months:
        return None
    return {
        "slug": slugify(goal),
        "title": data.get("title") or goal.strip().title(),
        "goal": goal,
        "level": level or "Beginner",
        "duration": duration or "2 months",
        "total_days": sum(len(w.get("days", [])) for m in months for w in m.get("weeks", [])),
        "template": False,
        "months": months,
    }
