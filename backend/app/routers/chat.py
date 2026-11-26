"""Roadmap Agent — one small state machine in chat.

Stages: greeting -> profile_q -> profile_ready -> roadmap -> done
Profile questions are asked one at a time and saved to the profile.
"""
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import get_current_user
from ..db import (connect, get_profile_row, jloads, log_activity, now_iso,
                  profile_is_complete, profile_to_dict, upsert_profile)
from ..services import compute_progress, generate_roadmap_for_user

router = APIRouter(prefix="/api/chat", tags=["chat"])

QUESTIONS = [
    ("goal", "What's your goal? For example: Web Developer, Data Analyst, or Python."),
    ("level", "What's your current level — Beginner, Intermediate, or Advanced?"),
    ("skills", "What skills do you already know? (comma-separated, or say 'none')"),
    ("time_per_day", "How much time can you give each day? (for example: 1 hour)"),
    ("duration", "In how long do you want to finish? (for example: 2 months)"),
    ("learning_style", "How do you like to learn — videos, reading, or hands-on projects?"),
    ("language", "Which language do you prefer for learning? (for example: English)"),
    ("interests", "What are your interests? (comma-separated)"),
    ("experience", "Tell me briefly about your experience — have you built anything before?"),
]
FIELD_ORDER = [f for f, _ in QUESTIONS]
QUESTION_MAP = dict(QUESTIONS)

KNOWN_SKILLS = ["python", "javascript", "html", "css", "react", "node", "node.js", "sql",
                "java", "c++", "django", "flask", "fastapi", "git", "figma", "excel",
                "typescript", "vue", "angular", "flutter", "aws", "docker", "mongodb",
                "postgresql", "tailwind", "next.js", "php", "kotlin", "swift", "go", "rust"]


class ChatIn(BaseModel):
    message: str


def _split_list(text: str):
    parts = re.split(r",| and |&", text)
    return [p.strip().title() for p in parts if p.strip() and p.strip().lower() != "none"]


def _get_state(conn, user_id):
    row = conn.execute("SELECT * FROM chat_state WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return "greeting", []
    return row["stage"], jloads(row["asked"], [])


def _set_state(conn, user_id, stage, asked):
    conn.execute(
        """INSERT INTO chat_state (user_id, stage, asked, updated_at) VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET stage=excluded.stage, asked=excluded.asked,
           updated_at=excluded.updated_at""",
        (user_id, stage, __import__("json").dumps(asked), now_iso()),
    )
    conn.commit()


def _next_question(asked):
    for f in FIELD_ORDER:
        if f not in asked:
            return f
    return None


def _parse_answer(field, text):
    text = text.strip()
    if field in ("skills", "interests"):
        return _split_list(text)
    if field == "level":
        low = text.lower()
        for lvl in ("beginner", "intermediate", "advanced"):
            if lvl in low:
                return lvl.title()
        return text
    return text


def _extract_cv(conn, user_id, text):
    """Extract obvious fields from CV text the frontend sends as '[CV] ...'."""
    found = {}
    m = re.search(r"(?im)^\s*name\s*[:\-]\s*(.+)$", text)
    if m:
        found["name"] = m.group(1).strip()
    skills = sorted({s for s in KNOWN_SKILLS if re.search(rf"(?i)\b{re.escape(s)}\b", text)})
    if skills:
        found["skills"] = [s.title() for s in skills]
    m = re.search(r"(\d+)\s*(?:\+)?\s*(?:years?|yrs?)(?:\s+of)?\s+experience", text, re.I)
    if m:
        found["experience"] = f"{m.group(1)} years of experience"
    elif re.search(r"(?i)experience", text):
        found["experience"] = "Experience listed in CV"
    if found:
        upsert_profile(conn, user_id, found)
    return found


def _engaging_questions(profile):
    goal = (profile or {}).get("goal") or "your goal"
    return [
        f"What excites you most about becoming a {goal}?",
        "How will you use your first project once you finish it?",
    ]


@router.post("")
async def chat(body: ChatIn, user: dict = Depends(get_current_user)):
    msg = (body.message or "").strip()
    low = msg.lower()
    user_id = user["id"]
    conn = connect()
    try:
        profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
        stage, asked = _get_state(conn, user_id)

        # ---- CV upload note ------------------------------------------------
        if low.startswith("[cv]"):
            found = _extract_cv(conn, user_id, msg)
            profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
            bits = []
            if found.get("name"):
                bits.append(f"name: {found['name']}")
            if found.get("skills"):
                bits.append(f"skills: {', '.join(found['skills'])}")
            if found.get("experience"):
                bits.append(f"experience: {found['experience']}")
            if bits:
                reply = "Thanks! I saved this from your CV — " + "; ".join(bits) + ". "
            else:
                reply = "Thanks for sharing your CV. I couldn't pick out clear details, "
            if profile_is_complete(profile):
                _set_state(conn, user_id, "profile_ready", FIELD_ORDER)
                return {"reply": reply + "Your profile looks complete. Shall I build your roadmap? Just say 'build my roadmap'.",
                        "stage": "profile_ready", "roadmap_ready": False,
                        "roadmap_slug": None, "engaging_questions": _engaging_questions(profile)}
            nxt = _next_question(asked)
            if nxt:
                _set_state(conn, user_id, "profile_q", asked)
                return {"reply": reply + QUESTION_MAP[nxt], "stage": "profile_q",
                        "roadmap_ready": False, "roadmap_slug": None, "engaging_questions": []}
            _set_state(conn, user_id, "profile_ready", FIELD_ORDER)
            return {"reply": reply + "Your profile is complete. Shall I build your roadmap?",
                    "stage": "profile_ready", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": _engaging_questions(profile)}

        # ---- edit profile --------------------------------------------------
        if "edit my profile" in low or "update my profile" in low or "change my profile" in low:
            _set_state(conn, user_id, "profile_q", [])
            return {"reply": "Sure, let's update your profile. " + QUESTION_MAP["goal"],
                    "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}

        # ---- roadmap request ----------------------------------------------
        wants_roadmap = ("roadmap" in low and any(w in low for w in
                         ("build", "make", "create", "generate", "banao", "show", "give", "start", "my", "new", "another"))) \
            or "build my roadmap" in low or "roadmap banao" in low or "generate" in low
        if wants_roadmap:
            if not profile_is_complete(profile):
                nxt = _next_question(asked)
                _set_state(conn, user_id, "profile_q", asked)
                q = QUESTION_MAP[nxt] if nxt else "your goal"
                return {"reply": f"Let's finish your profile first, then I'll build your roadmap. {q}",
                        "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": []}
            goal = profile.get("goal")
            m = re.search(r"(?:for|as|become|becoming)\s+(?:a\s+)?([a-z][a-z &+./-]{2,40})", low)
            if "new roadmap" in low or "another roadmap" in low:
                goal = profile.get("goal")
            status, roadmap = await generate_roadmap_for_user(conn, user_id, goal)
            _set_state(conn, user_id, "done", FIELD_ORDER)
            note = (" (built from a template — the AI provider was not available, so this is a starter outline)"
                    if status == "template" else "")
            return {"reply": f"Your roadmap is ready — see it on the Roadmap page.{note}",
                    "stage": "done", "roadmap_ready": True,
                    "roadmap_slug": roadmap["slug"],
                    "engaging_questions": _engaging_questions(profile)}

        # ---- greeting / first turn -----------------------------------------
        if stage == "greeting" or (stage == "profile_q" and not asked and not profile.get("goal")):
            name = user["name"].split()[0]
            _set_state(conn, user_id, "profile_q", [])
            return {"reply": f"Hi {name}! I'm Hunar, your roadmap coach. I'll ask you a few quick questions to build your profile, then create your personal roadmap. {QUESTION_MAP['goal']}",
                    "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}

        # ---- answering a profile question ----------------------------------
        if stage == "profile_q":
            nxt = _next_question(asked)
            if nxt:
                value = _parse_answer(nxt, msg)
                upsert_profile(conn, user_id, {nxt: value})
                profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
                asked = asked + [nxt]
                nxt2 = _next_question(asked)
                if nxt2:
                    _set_state(conn, user_id, "profile_q", asked)
                    return {"reply": f"Got it. {QUESTION_MAP[nxt2]}", "stage": "profile_q",
                            "roadmap_ready": False, "roadmap_slug": None, "engaging_questions": []}
                _set_state(conn, user_id, "profile_ready", FIELD_ORDER)
                return {"reply": f"Your profile is complete — {profile.get('goal')}, {profile.get('level')}, {profile.get('time_per_day')} a day for {profile.get('duration')}. Shall I build your roadmap now? Just say 'build my roadmap'.",
                        "stage": "profile_ready", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": _engaging_questions(profile)}

        # ---- profile_ready: yes -> build ------------------------------------
        if stage == "profile_ready":
            if low.strip() in ("yes", "yeah", "sure", "ok", "okay", "please", "yes please") or "build" in low:
                status, roadmap = await generate_roadmap_for_user(conn, user_id, profile.get("goal"))
                _set_state(conn, user_id, "done", FIELD_ORDER)
                note = (" (built from a template — the AI provider was not available, so this is a starter outline)"
                        if status == "template" else "")
                return {"reply": f"Your roadmap is ready — see it on the Roadmap page.{note}",
                        "stage": "done", "roadmap_ready": True, "roadmap_slug": roadmap["slug"],
                        "engaging_questions": _engaging_questions(profile)}
            if "progress" in low:
                p = compute_progress(conn, user_id)
                return {"reply": f"You're on day {p['current_day']} of {p['total_days']} — {p['percent']}% done, with a {p['streak']}-day streak. Keep going!",
                        "stage": stage, "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": []}

        # ---- simple Q&A about roadmap / progress ----------------------------
        if "progress" in low:
            p = compute_progress(conn, user_id)
            return {"reply": f"You're on day {p['current_day']} of {p['total_days']} — {p['percent']}% done, with a {p['streak']}-day streak.",
                    "stage": stage, "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}
        if "task" in low:
            from ..services import build_today
            t = build_today(conn, user_id)
            done_n = sum(1 for x in t["tasks"] if x["done"])
            return {"reply": f"Today is day {t['day']}: {t['day_title']}. You have {done_n} of {len(t['tasks'])} tasks done. Your assignment: {t['assignment']['title']}",
                    "stage": stage, "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}
        if "roadmap" in low:
            from ..db import get_roadmap, get_user_roadmap_slug
            cur = get_user_roadmap_slug(conn, user_id)
            if cur and cur.get("roadmap_slug"):
                rm = get_roadmap(conn, cur["roadmap_slug"])
                return {"reply": f"Your current roadmap is '{rm['title']}' ({rm['duration']}, {rm['total_days']} days). You're on day {cur['current_day']}.",
                        "stage": stage, "roadmap_ready": False, "roadmap_slug": rm["slug"],
                        "engaging_questions": []}
            return {"reply": "You don't have a roadmap yet. Say 'build my roadmap' and I'll create one for you.",
                    "stage": stage, "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}
        return {"reply": "I can help with your profile, roadmap, tasks and progress. Say 'build my roadmap' when you're ready, or ask me about your progress.",
                "stage": stage, "roadmap_ready": False, "roadmap_slug": None,
                "engaging_questions": []}
    finally:
        conn.close()
