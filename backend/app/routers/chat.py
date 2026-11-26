"""Roadmap Agent — one small state machine in chat.

Stages: greeting -> profile_q -> profile_ready -> roadmap -> done
Profile questions are asked one at a time and saved to the profile.

Routing rules (fixed 2026-11-26 — the old router had the same class of bug
as the old Hunar: a plain "Hello" could end up building a roadmap, and a
profile answer was thrown away by the greeting):
- A roadmap is built ONLY on an EXPLICIT roadmap request ("build my roadmap",
  "generate a roadmap", "roadmap banao", "new roadmap", ...). Bare words like
  "generate" or "build" never trigger one, and "build my profile" builds the
  PROFILE, never a roadmap.
- "build my profile" (or complete/create my profile) (re)starts profile
  questioning: one question at a time, each answer saved.
- The greeting runs ONCE (stage == "greeting"). After that a message is
  treated as the answer to the pending profile question, or as a general
  question answered by one short LLM call (fast path) — or by a fast canned
  reply when no provider key is set. General questions never start a roadmap.
- Info requests (progress / tasks / roadmap / profile) are answered even
  while profile questions are pending, and the pending question is asked
  again right after.
"""
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import get_current_user
from ..db import (connect, get_profile_row, get_roadmap, get_user_roadmap_slug,
                  jloads, log_activity, now_iso, profile_is_complete,
                  profile_to_dict, upsert_profile)
from ..llm import llm_available, llm_chat
from ..services import build_today, compute_progress, generate_roadmap_for_user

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

# ---- intent phrases ---------------------------------------------------------
# Roadmap: ONLY these explicit phrases start a roadmap. "show my roadmap"
# is a VIEW request (answered by the info branch), and bare "generate" or
# "build" never trigger one.
ROADMAP_PHRASES = (
    "build my roadmap", "create my roadmap", "make my roadmap",
    "generate my roadmap", "generate a roadmap", "generate roadmap",
    "build a roadmap", "create a roadmap", "make a roadmap",
    "build roadmap", "build me a roadmap", "create me a roadmap",
    "make me a roadmap", "generate a new roadmap", "generate new roadmap",
    "roadmap banao", "banao roadmap", "new roadmap", "another roadmap",
    "build the roadmap", "create the roadmap",
)
# Profile: (re)starts profile questioning. "build my profile" is a PROFILE
# request, never a roadmap request.
PROFILE_BUILD_PHRASES = (
    "build my profile", "complete my profile", "create my profile",
    "make my profile", "set up my profile", "setup my profile",
    "start my profile", "profile banao", "banao profile",
    "build profile", "complete profile", "create profile",
    "edit my profile", "update my profile", "change my profile",
    "my profile banao",
)
# Confirmations to "Shall I build your roadmap?" (profile_ready stage only).
CONFIRM_YES = {"yes", "yeah", "yep", "sure", "ok", "okay", "please",
               "yes please", "do it", "go ahead", "build it", "yes, build it"}

GREETINGS = {"hi", "hello", "hey", "salam", "assalamualaikum", "aoa",
             "good morning", "good afternoon", "good evening", "yo", "salaam"}
# A message is a question when it ends with "?" or opens with a question
# word/phrase aimed at the agent. "can do 2 hours" is an ANSWER, not a
# question, so bare "can" alone does not count.
QUESTION_OPENERS = (
    "what", "how", "why", "when", "where", "which", "who", "whom", "whose",
    "can you", "could you", "should i", "would you", "will you", "is there",
    "are there", "do you", "does", "tell me", "explain",
    "kya", "kaise", "kyun", "kab", "kahan", "kaun", "kis",
)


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


_GOAL_PATTERNS = [
    r"(?i)i want to (?:become|be)\s+(?:a\s+|an\s+)?(.+)",
    r"(?i)i want to learn\s+(.+)",
    r"(?i)(?:become|becoming)\s+(?:a\s+|an\s+)?(.+)",
    r"(?i)my goal is\s+(?:to become\s+(?:a\s+|an\s+)?)?(.+)",
    r"(?i)goal\s*[:\-]\s*(.+)",
    r"(?i)(?:roadmap|plan)\s+for\s+(?:a\s+|an\s+)?(.+)",
]


def _extract_goal(text):
    """Pull a clean goal out of "I want to become a web developer" etc.
    Returns None when the text is already just a goal ("Web Developer")."""
    t = (text or "").strip()
    for pat in _GOAL_PATTERNS:
        m = re.search(pat, t)
        if m:
            g = m.group(1).strip()
            # Cut off trailing clauses (duration, purpose, politeness).
            g = re.split(r"(?i)\s+(?:in\s+\d+\s*(?:months?|weeks?)|to\s+|for\s+me|please|now)\b",
                         g)[0].strip()
            g = g.strip(" .!").strip()
            if 1 <= len(g) <= 40 and "roadmap" not in g.lower():
                if g.islower() or g.isupper():
                    g = g.title()
                return g
    return None


def _parse_answer(field, text):
    text = text.strip()
    if field == "goal":
        return _extract_goal(text) or text
    if field in ("skills", "interests"):
        return _split_list(text)
    if field == "level":
        low = text.lower()
        for lvl in ("beginner", "intermediate", "advanced"):
            if lvl in low:
                return lvl.title()
        return text
    return text


def _is_greeting(low):
    t = low.strip().strip("!., ")
    return t in GREETINGS or any(t.startswith(g + " ") for g in GREETINGS)


def _looks_like_question(msg):
    t = (msg or "").strip().lower()
    if t.endswith("?"):
        return True
    return any(t.startswith(w + " ") or t == w for w in QUESTION_OPENERS)


def _wants_roadmap(low):
    return any(p in low for p in ROADMAP_PHRASES)


def _wants_profile_build(low):
    return any(p in low for p in PROFILE_BUILD_PHRASES)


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


def _canned_reply(profile, msg):
    """Fast local reply for common intents when no provider key is set
    (so the agent still answers instead of staying silent)."""
    low = (msg or "").strip().lower()
    goal = (profile or {}).get("goal")
    if _is_greeting(low):
        if goal:
            return f"Hi! Good to see you. Your goal is {goal} — want me to build your roadmap, or ask me anything."
        return "Hi! I'm Hunar, your roadmap coach. Tell me your goal and I'll build your profile and your personal day-by-day roadmap."
    if any(p in low for p in ("what can you do", "what do you do", "how does this work",
                              "how do you work", "what is hunar", "help me", "help")):
        return ("I help you become what you want to be. Tell me your goal and I'll ask a few quick questions "
                "to build your profile, then create your personal day-by-day roadmap with videos, links and "
                "assignments. You can also ask me about your progress or today's tasks.")
    if "who are you" in low or "your name" in low:
        return "I'm Hunar, your roadmap coach. I build your profile and your personal day-by-day learning roadmap."
    if "thank" in low:
        return "You're welcome! Keep going — one day at a time."
    if any(w in low for w in ("bye", "goodbye", "good night", "allah hafiz", "khuda hafiz")):
        return "Goodbye! Your progress is saved — come back anytime and we'll continue."
    if "what is a roadmap" in low or "what's a roadmap" in low:
        return ("A roadmap is your personal day-by-day learning plan: what to learn each day, which video to watch, "
                "which links to read, and a small assignment — until you reach your goal. Say 'build my roadmap' and I'll make one for you.")
    if goal:
        return (f"I'm here to help with your {goal} journey. Ask me about your roadmap, tasks or progress — "
                "or say 'build my roadmap' when you're ready.")
    return ("I can help with your profile, roadmap, tasks and progress. Tell me your goal and I'll build your profile, "
            "or say 'build my roadmap' when you're ready.")


async def _chat_reply(conn, profile, msg):
    """One short LLM reply for a general question (the fast path: a single
    short call, never a multi-step roadmap call). Returns None when no
    provider is available or the call fails — the caller falls back to a
    canned reply. Never starts a roadmap."""
    if not llm_available(conn):
        return None
    goal = (profile or {}).get("goal")
    system = (
        "You are Hunar, a friendly career roadmap coach. Answer in plain, easy English. "
        "Keep replies short (2-4 sentences). You help users build a complete profile "
        "(goal, level, skills, time per day, duration, learning style, language, interests, experience) "
        "and then build them a day-by-day roadmap with videos, links and assignments. "
        "If the user asks about something else, answer helpfully and briefly. "
        "Never start building a roadmap unless the user explicitly asks for one."
    )
    if goal:
        system += f" The user's goal is {goal}."
    try:
        text, _, _, _ = await llm_chat(
            conn,
            [{"role": "system", "content": system}, {"role": "user", "content": msg}],
            timeout=30.0,
        )
        return (text or "").strip() or None
    except Exception:
        return None


def _info_reply(conn, user_id, profile, low):
    """Answer an info request (progress / tasks / roadmap / profile).
    Returns a reply string, or None when the message is not an info request."""
    if "progress" in low:
        p = compute_progress(conn, user_id)
        return (f"You're on day {p['current_day']} of {p['total_days']} — {p['percent']}% done, "
                f"with a {p['streak']}-day streak. Keep going!")
    if "task" in low:
        t = build_today(conn, user_id)
        done_n = sum(1 for x in t["tasks"] if x["done"])
        return (f"Today is day {t['day']}: {t['day_title']}. You have {done_n} of {len(t['tasks'])} "
                f"tasks done. Your assignment: {t['assignment']['title']}")
    if "roadmap" in low:
        cur = get_user_roadmap_slug(conn, user_id)
        if cur and cur.get("roadmap_slug"):
            rm = get_roadmap(conn, cur["roadmap_slug"])
            return (f"Your current roadmap is '{rm['title']}' ({rm['duration']}, {rm['total_days']} days). "
                    f"You're on day {cur['current_day']}.")
        return "You don't have a roadmap yet. Say 'build my roadmap' and I'll create one for you."
    if "profile" in low:
        if profile_is_complete(profile):
            return (f"Your profile is complete — {profile.get('goal')}, {profile.get('level')}, "
                    f"{profile.get('time_per_day')} a day for {profile.get('duration')}.")
        missing = [f for f in ("goal", "level", "time_per_day", "duration")
                   if not profile.get(f)]
        return (f"Your profile is not complete yet — still missing: {', '.join(missing)}. "
                "Say 'build my profile' and I'll ask you the questions.")
    return None


def _roadmap_done_reply(status, roadmap, profile):
    note = (" (built from a template — the AI provider was not available, so this is a starter outline)"
            if status == "template" else "")
    return {"reply": f"Your roadmap is ready — see it on the Roadmap page.{note}",
            "stage": "done", "roadmap_ready": True, "roadmap_slug": roadmap["slug"],
            "engaging_questions": _engaging_questions(profile)}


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
            # Fields the CV already filled in must not be asked again.
            asked = asked + [f for f in found if f in FIELD_ORDER and f not in asked]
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

        # ---- build / complete my profile -----------------------------------
        # (Re)starts profile questioning. This is a PROFILE request, never a
        # roadmap request — it is checked before the roadmap check on purpose.
        if _wants_profile_build(low):
            _set_state(conn, user_id, "profile_q", [])
            return {"reply": "Sure, let's build your profile. " + QUESTION_MAP["goal"],
                    "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}

        # ---- roadmap request (explicit phrases only) ------------------------
        if _wants_roadmap(low):
            if not profile_is_complete(profile):
                nxt = _next_question(asked)
                _set_state(conn, user_id, "profile_q", asked)
                q = QUESTION_MAP[nxt] if nxt else "your goal"
                return {"reply": f"Let's finish your profile first, then I'll build your roadmap. {q}",
                        "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": []}
            goal = _extract_goal(msg) or profile.get("goal")
            status, roadmap = await generate_roadmap_for_user(conn, user_id, goal)
            _set_state(conn, user_id, "done", FIELD_ORDER)
            return _roadmap_done_reply(status, roadmap, profile)

        # ---- greeting / first turn (runs ONCE) ------------------------------
        if stage == "greeting":
            name = user["name"].split()[0]
            if profile_is_complete(profile):
                _set_state(conn, user_id, "profile_ready", FIELD_ORDER)
                return {"reply": f"Hi {name}! Welcome back. Your profile is complete — {profile.get('goal')}, {profile.get('level')}. Want me to build your roadmap, or ask me anything?",
                        "stage": "profile_ready", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": _engaging_questions(profile)}
            # The first message may already state the goal
            # ("I want to become a web developer") — save it, don't ask again.
            goal = _extract_goal(msg)
            if goal:
                upsert_profile(conn, user_id, {"goal": goal})
                profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
                _set_state(conn, user_id, "profile_q", ["goal"])
                return {"reply": f"Great choice — {goal}! {QUESTION_MAP['level']}",
                        "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": []}
            _set_state(conn, user_id, "profile_q", [])
            return {"reply": f"Hi {name}! I'm Hunar, your roadmap coach. I'll ask you a few quick questions to build your profile, then create your personal roadmap. {QUESTION_MAP['goal']}",
                    "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}

        # ---- answering a profile question ----------------------------------
        if stage == "profile_q":
            nxt = _next_question(asked)
            if nxt is None:
                # All questions asked (defensive) — mark the profile ready.
                _set_state(conn, user_id, "profile_ready", FIELD_ORDER)
                return {"reply": f"Your profile is complete — {profile.get('goal')}, {profile.get('level')}, {profile.get('time_per_day')} a day for {profile.get('duration')}. Shall I build your roadmap now? Just say 'build my roadmap'.",
                        "stage": "profile_ready", "roadmap_ready": False, "roadmap_slug": None,
                        "engaging_questions": _engaging_questions(profile)}
            # Info requests work even mid-profile: answer, then ask the
            # pending question again so profile building stays on track.
            info = _info_reply(conn, user_id, profile, low)
            if info is not None:
                return {"reply": info + f" {QUESTION_MAP[nxt]}", "stage": "profile_q",
                        "roadmap_ready": False, "roadmap_slug": None, "engaging_questions": []}
            # A greeting or a question is not an answer: reply briefly,
            # then ask the pending question again.
            if _is_greeting(low):
                return {"reply": f"Hi! {QUESTION_MAP[nxt]}", "stage": "profile_q",
                        "roadmap_ready": False, "roadmap_slug": None, "engaging_questions": []}
            if _looks_like_question(msg):
                ans = await _chat_reply(conn, profile, msg)
                reply = (ans or _canned_reply(profile, msg)) + f" {QUESTION_MAP[nxt]}"
                return {"reply": reply, "stage": "profile_q",
                        "roadmap_ready": False, "roadmap_slug": None, "engaging_questions": []}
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

        # ---- profile_ready: "yes" -> build the roadmap ----------------------
        if stage == "profile_ready":
            if low.strip() in CONFIRM_YES:
                status, roadmap = await generate_roadmap_for_user(conn, user_id, profile.get("goal"))
                _set_state(conn, user_id, "done", FIELD_ORDER)
                return _roadmap_done_reply(status, roadmap, profile)

        # ---- info requests (progress / tasks / roadmap / profile) -----------
        info = _info_reply(conn, user_id, profile, low)
        if info is not None:
            return {"reply": info, "stage": stage, "roadmap_ready": False,
                    "roadmap_slug": None, "engaging_questions": []}

        # ---- general question: one short LLM reply (fast), never a roadmap --
        ans = await _chat_reply(conn, profile, msg)
        reply = ans or _canned_reply(profile, msg)
        return {"reply": reply, "stage": stage, "roadmap_ready": False,
                "roadmap_slug": None, "engaging_questions": []}
    finally:
        conn.close()
