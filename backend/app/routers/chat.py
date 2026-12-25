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

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..db import (add_message, connect, create_thread, delete_thread,
                  get_profile_row, get_roadmap, get_thread, get_thread_messages,
                  get_user_roadmap_slug, jloads, list_threads, log_activity,
                  now_iso, profile_is_complete, profile_to_dict,
                  rename_thread, title_from_message, unique_thread_title,
                  upsert_profile)
from ..duration import extract_duration
from ..llm import llm_available, llm_chat
from ..providers import list_chat_models
from ..search import tavily_chat_search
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
    "roadmap bana do", "bana do roadmap", "roadmap bana", "bana do",
    "roadmap chahiye",
    "build the roadmap", "create the roadmap",
    "change my roadmap", "change roadmap", "roadmap change", "switch my roadmap",
    "update my roadmap", "roadmap badlo", "roadmap badal", "mera roadmap change",
    "goal change", "change my goal", "switch my goal",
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
    # Length cap: a normal message (or pasted CV text) fits easily;
    # unbounded input only burns model tokens. Over -> clean 422.
    message: str = Field(max_length=20000)
    # Model chosen in the chat model-switcher (provider id). Optional:
    # absent means the Admin Panel's active provider.
    provider_id: str | None = None
    save_history: bool = True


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
    r"(?i)(?:main|mein|mujhe|mujy)\s+(.+?)\s+(?:banna|banana|bana)\s+(?:chahta|chahti|hai|chahiye)",
    r"(?i)(?:i want to switch to|switch to|change (?:my )?(?:goal|roadmap) to)\s+(?:a\s+|an\s+)?(.+)",
    r"(?i)(?:mera goal|my goal)\s+(?:ab\s+)?(.+?)\s+(?:hai|is)\b",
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
            # "Data Analyst, change my goal" -> "Data Analyst"
            g = re.split(r"(?i)[,;]?\s*(?:change|switch|badlo|badal)\b.*$",
                         g)[0].strip(" ,")
            g = re.sub(r"(?i)\s+(roadmap|ka roadmap|ki roadmap|change karo|badal do|bana do)$","",g.strip(" .!")).strip()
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
    if any(p in low for p in ROADMAP_PHRASES):
        return True
    # "Now build my road map" (two words) is the same explicit request —
    # without this it fell through to general chat and the trained model
    # answered with raw roadmap JSON in the chat (seen live 2026-12-25).
    if re.search(r"\b(build|create|make|generate)\b[^?]*\broad ?map\b", low):
        return True
    if re.search(r"\broad ?map\b[^?]*\b(banao|bana do|chahiye|change|badlo|badal)\b", low):
        return True
    return False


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


# One-line plain-English answers for the topics users ask about most.
# Used by the canned reply so a general question gets an answer about ITS
# topic, not the same generic line every time.
_TOPIC_BLURBS = {
    "python": "Python is a beginner-friendly programming language used for websites, data analysis and AI. Start with variables and loops, then build small programs every day.",
    "javascript": "JavaScript is the language of the web — it makes websites interactive. Start with variables and functions, then learn the DOM so you can change a page with code.",
    "html": "HTML is the skeleton of every web page — headings, paragraphs, links, images and forms. You can learn the basics in a week by building real pages.",
    "css": "CSS is what makes a web page look good — colours, layout, spacing and responsive design. Learn it right after HTML, by styling pages you build.",
    "react": "React is a JavaScript library for building user interfaces with reusable components. Learn JavaScript first, then components, props and state.",
    "sql": "SQL is the language for asking questions of a database — SELECT, WHERE, JOIN and GROUP BY. Practise on a real database and you will pick it up fast.",
    "java": "Java is a widely used language for apps, backend systems and Android. Start with variables and object-oriented basics, then build small projects.",
    "data analyst": "A Data Analyst turns raw data into answers — Excel, SQL and Python, plus charts and dashboards. It is one of the fastest careers to enter.",
    "data science": "Data Science combines Python, statistics and machine learning to find patterns in data. Start with Python and SQL, then statistics.",
    "machine learning": "Machine Learning teaches computers to learn from data instead of following fixed rules. Start with Python, then supervised learning.",
    "web developer": "A Web Developer builds websites — HTML and CSS first, then JavaScript, then a framework like React and a backend. A focused 2 months is enough for the basics.",
    "devops": "DevOps is about shipping software reliably — Linux, Git, Docker, CI/CD and cloud. Start with Linux and Git, then Docker.",
    "cyber security": "Cyber Security protects systems and data from attacks. Start with networking and Linux basics, then web security and the OWASP Top 10.",
    "ui/ux": "UI/UX Design is about making apps easy and pleasant to use — research, wireframes, Figma and visual design. Start by redesigning an app you use.",
    "digital marketing": "Digital Marketing is how businesses reach people online — content, SEO, social media and ads. Start with SEO and content, then practise on a real page.",
    "seo": "SEO is making a page rank higher on Google — good content, the right keywords, fast pages and links from other sites. Start with keyword research.",
    "flutter": "Flutter lets you build one app that runs on both Android and iPhone, using the Dart language. Learn Dart basics first, then widgets.",
    "cloud": "Cloud computing means renting servers and services (like AWS) instead of owning them. Start with the basic services — compute, storage and databases.",
    "blockchain": "Blockchain is a shared, tamper-proof record — the technology behind crypto and smart contracts. Start with how it works, then Solidity.",
}

# Words stripped when pulling the topic out of a question ("What is Python?"
# -> "Python"; "How do I learn JavaScript fast?" -> "JavaScript").
# "how", "you" and "your" are stripped too, so a small-talk message can
# never become the mangled topic "How You".
_TOPIC_STRIP = (
    "what is", "what are", "what's", "whats", "how do i", "how to", "how can i",
    "how do you", "tell me about", "tell me", "explain", "what does", "why is",
    "why should i learn", "should i learn", "can you explain", "please explain",
    "learn", "about", "the", "a", "an", "to", "for", "fast", "quickly", "easily",
    "best way", "best", "is", "are", "do", "i", "me", "my", "it", "in", "on",
    "become", "becoming", "get", "start", "started", "how", "you", "your",
    "roadmap", "from", "does", "did", "used", "use", "uses",
)


def _extract_topic(msg):
    """Pull the topic out of a general question, e.g. 'What is Python?'
    -> 'Python'. Returns '' when nothing useful is left."""
    t = (msg or "").strip().lower().rstrip("?!. ")
    # "In my roadmap, what is CSS?" is a question about CSS, not about
    # the roadmap — drop the roadmap framing before pulling the topic.
    t = re.sub(r"^(in|from|on)\s+(my|the|this)\s+road ?map\s*[,:\-]?\s*", "", t)
    t = re.sub(r"\b(in|from)\s+(my|the|this)\s+road ?map\b", "", t).strip()
    for prefix in ("what is", "what are", "what's", "whats", "how do i",
                   "how to", "how can i", "how do you", "tell me about",
                   "tell me", "explain", "what does", "why is",
                   "why should i learn", "should i learn", "can you explain",
                   "please explain"):
        if t.startswith(prefix + " "):
            t = t[len(prefix):].strip()
            break
    words = [w for w in re.split(r"\s+", t) if w not in _TOPIC_STRIP and len(w) > 1]
    if not words:
        return ""
    topic = " ".join(words[:3])
    return topic.title()


# Small talk — "how are you", "what's up", "how's it going". These are NOT
# questions about a topic, so they must never reach _extract_topic (which
# would mangle "how are you" into the topic "How You").
SMALL_TALK = (
    "how are you", "how are you doing", "how are u", "how r you", "how r u",
    "how's it going", "hows it going", "how is it going", "how's life",
    "hows life", "what's up", "whats up", "what is up", "how do you feel",
    "how are things", "how's everything", "hows everything", "how you doing",
    "how you doin", "are you ok", "are you okay", "how is your day",
    "how was your day", "good to see you",
)
def _is_small_talk(low: str) -> bool:
    """'How are you', 'what's up' and friends are small talk, not topic
    questions — they must never reach _extract_topic (which would mangle
    'how are you' into the topic 'How You'). Matches the whole message or
    a message that opens with one of these phrases."""
    t = (low or "").strip().strip("!.,? ")
    return any(t == p or t.startswith(p + " ") for p in SMALL_TALK)


def _canned_reply(profile, msg):
    """Fast local reply for common intents when no provider key is set
    (so the agent still answers instead of staying silent). Every intent
    gets its OWN reply, and a general question gets an answer about its own
    topic — never the same generic line for different questions."""
    low = (msg or "").strip().lower()
    goal = (profile or {}).get("goal")
    # Small talk first: "how are you" is a greeting, not a topic question.
    # Answer it naturally instead of pitching the roadmap or mangling it
    # into a topic ("How You").
    if _is_small_talk(low):
        if goal:
            return (f"I'm doing great, thanks for asking! How are you doing? "
                    f"Whenever you're ready, I can help with your {goal} journey — "
                    "your roadmap, tasks or progress.")
        return ("I'm doing great, thanks for asking! How are you doing? "
                "Tell me your goal and I'll build your profile and roadmap.")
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
    if "how long" in low or "how much time" in low or "how many days" in low:
        if goal:
            dur = (profile or {}).get("duration") or "2 months"
            return (f"Your {goal} roadmap takes {dur} if you follow it day by day — "
                    f"about {profile.get('time_per_day') or '1-2 hours'} a day. Say 'build my roadmap' and I'll set it up for you.")
        return ("Most roadmaps here take 1 to 3 months, a little every day. Tell me your goal and how much time "
                "you can give each day, and I'll build your personal plan.")
    if "how to learn" in low or "how do i learn" in low or "how to become" in low:
        topic = _extract_topic(msg)
        if topic:
            return (f"The best way to learn {topic}: start with the basics, practise a little every day, and build "
                    f"small projects as you go. I can make you a day-by-day {topic} roadmap with videos, links and "
                    "assignments — just say 'build my roadmap'.")
        return ("The best way to learn anything here: a little every day, with a video, some reading and a small "
                "assignment. Tell me your goal and I'll build your day-by-day roadmap.")
    if _looks_like_question(msg):
        topic = _extract_topic(msg)
        blurb = None
        if topic:
            key = topic.lower()
            for k, v in _TOPIC_BLURBS.items():
                if k in key or key in k:
                    blurb = v
                    break
        if blurb:
            return (f"{blurb} Want a full day-by-day plan for it? Say 'build my roadmap' and I'll make one for you.")
        if topic:
            return (f"{topic} is a skill you can learn step by step — start with the basics, practise a little "
                    f"every day, and build small projects as you go. I can build you a day-by-day {topic} roadmap "
                    "with videos, links and assignments — just say 'build my roadmap'.")
    # A lone level word ("Intermediate") gets its own acknowledgement.
    # (Checked before the bare-goal branch: a level is not a goal.)
    if low.strip().strip("!., ") in ("beginner", "intermediate", "advanced"):
        lvl = low.strip().strip("!., ").title()
        if goal:
            return (f"Got it — {lvl} level. Your profile has {goal} at {profile.get('level') or 'no level yet'}. "
                    "Say 'build my profile' to update it, or ask me anything.")
        return f"Got it — {lvl} level. Now tell me your goal and I'll build your profile."
    # A short message naming a goal/role ("Data Analyst") while a profile
    # already exists: acknowledge it as a possible new goal, don't repeat
    # the generic line.
    bare = _looks_like_bare_goal(msg)
    if bare:
        if goal and bare.lower() != goal.lower():
            return (f"You mentioned {bare} — your current goal is {goal}. If you want to switch to {bare}, "
                    f"say 'build my profile' and I'll update your goal, or 'build my roadmap' to build a {bare} roadmap.")
        if not goal:
            return (f"{bare} is a great goal. Say 'build my profile' and I'll ask you a few quick questions, "
                    f"then build your {bare} roadmap.")
    if goal:
        return (f"I'm here to help with your {goal} journey. Ask me about your roadmap, tasks or progress — "
                "or say 'build my roadmap' when you're ready.")
    return ("I can help with your profile, roadmap, tasks and progress. Tell me your goal and I'll build your profile, "
            "or say 'build my roadmap' when you're ready.")


_DAILY_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\s*"
    r"(?:daily|a day|per day|each day|every day)", re.I)
_DURATION_HINTS = ("study", "roadmap", "learn", "become", "goal", "finish",
                   "daily", "hours", "hour", "plan")


def _known_details_line(profile, msg, history=None):
    """One clear line of what the user already told us (goal, level,
    daily study time, time frame, known skills), from the saved profile
    first and then from what they said earlier in this chat.

    The trained 1.7B model forgets earlier turns and re-asks questions
    the user already answered (verified 2026-12-24: asked 'how many
    weeks did I say?' it replied with new questions). Putting the known
    details in front of it on every chat call means it never has to
    remember them. Returns '' when nothing is known yet, so questioning
    still happens when details really are missing."""
    profile = profile or {}
    # What the user said in chat, newest first (a goal change wins).
    said = [h.get("content") or "" for h in (history or [])
            if h.get("role") not in ("agent", "assistant")]
    said.append(msg or "")
    said = [s for s in reversed(said) if s.strip()]

    def from_chat(fn):
        for text in said:
            value = fn(text)
            if value:
                return value
        return None

    goal = profile.get("goal") or from_chat(_extract_goal)
    level = profile.get("level") or from_chat(
        lambda t: next((lvl.title() for lvl in
                        ("beginner", "intermediate", "advanced")
                        if lvl in t.lower()), None))

    def _daily(text):
        m = _DAILY_RE.search(text)
        if not m:
            return None
        unit = "minutes" if m.group(2).lower().startswith("min") else "hours"
        return f"{m.group(1)} {unit}"

    daily = profile.get("time_per_day") or from_chat(_daily)

    def _duration(text):
        if not any(h in text.lower() for h in _DURATION_HINTS):
            return None
        return extract_duration(text)

    duration = profile.get("duration") or from_chat(_duration)
    skills = profile.get("skills") or []
    if isinstance(skills, str):
        skills = [skills]

    bits = []
    if goal:
        bits.append(f"goal: {goal}")
    if level:
        bits.append(f"level: {level}")
    if daily:
        bits.append(f"daily study time: {daily}")
    if duration:
        bits.append(f"time frame: {duration}")
    if skills:
        bits.append(f"already knows: {', '.join(skills)}")
    if not bits:
        return ""
    return ("[Known details about me — please use these and do not ask "
            "me for them again: " + "; ".join(bits) + ".]")


_RECALL_PATTERNS = (
    r"\bdid i (say|tell|mention|choose|pick)\b",
    r"\bwhat (is|was) my (goal|level|duration|time ?frame|plan)\b",
    r"\bhow (many|much)\b[^?]*\b(did i|i said|my)\b",
    r"\bmera goal\b", r"\bmaine kya (kaha|bataya)\b",
    r"\bkitne (weeks|hafte|ghante|hours)\b[^?]*\b(kaha|bataya)\b",
)


def _is_recall_question(msg):
    """The user is asking what THEY told us earlier ('how many weeks did
    I say?', 'what is my goal?') — answer from the known details."""
    low = (msg or "").lower()
    return any(re.search(p, low) for p in _RECALL_PATTERNS)


# ---- chat reply guard -------------------------------------------------------
# The trained 1.7B model sometimes answers a general question with raw
# roadmap JSON, or echoes its own system prompt back as the reply (both
# seen live 2026-12-25: "current prime minister of Pakistan" -> roadmap
# JSON; "talk to me in roman urdu" -> the system prompt verbatim). Raw
# JSON/code and the system prompt must NEVER reach the user in chat.
_PROMPT_LEAK_MARKERS = (
    "a friendly assistant and career coach. answer every user question",
    "reply in the user's language: roman urdu question",
    "roadmaps and module details are returned as json",
    "use the search tools and answer only from the results",
    "never ask 'are you ready?' instead of a roadmap",
    "convert minutes to hours correctly: 30 minutes is 0.5 hours",
    "the phase durations must add up to exactly the time frame",
    "no verified resource found' for links, or say you cannot verify",
)


def _is_bad_chat_reply(text):
    """True when a model chat reply is raw roadmap JSON/code or an echo
    of the system prompt — neither may ever be shown in chat."""
    t = (text or "").strip()
    if not t:
        return True
    low = re.sub(r"\s+", " ", t.lower())
    if any(m in low for m in _PROMPT_LEAK_MARKERS):
        return True
    # Roadmap JSON (trained phases/modules shape or website months shape),
    # bare or inside a code fence.
    body = re.sub(r"^```(?:json)?\s*", "", t)
    if body.startswith("{") and any(
            k in body for k in ('"summary"', '"phases"', '"modules"',
                                '"duration_weeks"', '"months"')):
        return True
    if '"summary"' in body and '"phases"' in body:
        return True
    return False


# The known-details line (goal + level + daily hours + time frame) is
# exactly the trained model's roadmap trigger: attached to EVERY general
# question it made the model answer with roadmap JSON instead of the
# answer. It now rides only with recall questions and messages that are
# actually about the goal/roadmap/study plan.
_DETAILS_TOPIC_WORDS = (
    "roadmap", "road map", "goal", "profile", "study", "learn", "career",
    "become", "weeks", "hours", "plan", "task", "progress", "banna",
    "seekhna", "parhai",
)


_TOPIC_QUESTION_RE = re.compile(
    r"\b(what is|what are|what does|how does|how do|how can|explain|"
    r"tell me about|difference between|why is|why do|kya hai|"
    r"kaise kaam)\b", re.I)


def _is_topic_question(msg):
    """A question ABOUT a topic ('In my roadmap, what is CSS?',
    'Explain JavaScript functions') — it wants the topic explained,
    never roadmap info and never the known-details roadmap trigger."""
    if _is_recall_question(msg):
        return False
    return bool(_TOPIC_QUESTION_RE.search(msg or ""))


def _details_relevant(msg):
    if _is_recall_question(msg):
        return True
    if _is_topic_question(msg):
        return False
    low = (msg or "").lower()
    return any(w in low for w in _DETAILS_TOPIC_WORDS)


def _clean_history(history):
    """History for the model, with poisoned turns removed: a past raw-JSON
    or prompt-echo reply in history teaches the model to repeat it."""
    out = []
    for h in (history or [])[-10:]:
        content = h.get("content")
        if not content:
            continue
        if h.get("role") == "agent" and _is_bad_chat_reply(content):
            continue
        out.append({"role": "assistant" if h.get("role") == "agent" else "user",
                    "content": content})
    return out


def _clean_fallback_reply(msg):
    """Plain-English fallback when the model reply was JSON/prompt echo
    twice. Understands the actual message; never guesses live facts."""
    low = (msg or "").lower()
    if "roman urdu" in low or "urdu" in low:
        return ("Yes, I understand Roman Urdu. I'll reply in English for "
                "now — ask me anything about your goal or roadmap.")
    if any(w in low for w in ("current", "latest", "today", "news",
                              "prime minister", "president", "price",
                              "weather", "score", "wazir", "mausam",
                              "khabar", "gold", "dollar", "petrol",
                              "population", "aabadi", "rate")):
        return ("I can't verify live information right now, so I won't "
                "guess. Ask me about your goal, roadmap or studies and "
                "I'll help right away.")
    return ("Sorry, I couldn't answer that properly. Please ask again in "
            "simple English, or ask me about your goal and roadmap.")


_REALTIME_PATTERNS = (
    r"\bcurrent (prime minister|president|pm|chief minister|governor|ceo)\b",
    r"\bwho is (the )?(current|new)? ?(prime minister|president|pm|chief minister|governor)\b",
    r"\b(prime minister|president|chief minister) of\b",
    r"\b(wazir[- ]?e[- ]?azam|sadar[- ]?e[- ]?pakistan|wazir e azam)\b",
    r"\b(latest|today'?s|breaking|aaj ki|taaza) (news|khabar|khabrain)\b",
    r"\b(weather|temperature|mausam)\b",
    r"\b(price|rate|qeemat|daam) of (gold|dollar|petrol|bitcoin|sona)\b",
    r"\b(gold|dollar|petrol|bitcoin|sona) (price|rate|qeemat|daam)\b",
    r"\bexchange rate\b",
    r"\b(live|today'?s) (score|match)\b",
    r"\b(population|aabadi) of\b",
    r"\bwho won\b",
)


def _is_realtime_question(msg):
    """Live/current facts the model cannot verify from training. Left to
    the model it guesses (verified 2026-12-25: named a former prime
    minister as the current one). These are answered from Tavily live
    search when a key is configured; without live data the reply is a
    clean 'cannot verify' instead of a guess."""
    low = (msg or "").lower()
    return any(re.search(p, low) for p in _REALTIME_PATTERNS)


def _needs_live_search(msg):
    """Chat questions that should be answered from live web data
    (Tavily search/extract), not only from the model's training:
    real-time facts, external/daily-life questions, and roadmap-topic
    explanations. Personal/recall/small-talk/maths messages never
    spend search quota."""
    low = (msg or "").strip().lower()
    if not low or _is_small_talk(low) or _is_greeting(low):
        return False
    if _is_recall_question(msg):
        return False
    if re.search(r"\d\s*[-+*/x×]\s*\d", low):  # maths: model, no search
        return False
    if re.search(r"\bhow many\b[^?]*\b(total|hours|days|weeks|minutes)\b",
                 low) and re.search(r"\d", low):
        return False
    if any(p in low for p in ("my goal", "my profile", "my progress",
                              "my tasks", "mera goal", "meri profile")):
        return False
    # Personal intent is not an external fact question ("I want to
    # become prime minister" must not trigger a news search).
    if re.search(r"\b(i want to|i want|mujhe|main|mein)\b[^?]*"
                 r"\b(become|banna|banana|learn|seekhna)\b", low):
        return False
    if _is_realtime_question(msg) or _is_topic_question(msg):
        return True
    # Statement-style external fact requests with no "?" ("gold price
    # in Pakistan", "weather in Lahore", "capital of France",
    # "Pakistan population") also need live data.
    if re.search(r"\b(price|rate|weather|mausam|population|aabadi|"
                 r"capital|prime minister|president|wazir|news|khabar|"
                 r"score|petrol|gold|dollar|temperature|exchange|"
                 r"currency|stock)\b", low):
        return True
    # External factual / daily-life question ("who/when/where...",
    # "how can I improve my sleep?") — answer from live data when a
    # Tavily key is configured, clean model fallback when it is not.
    return _looks_like_question(msg)


def _search_query(msg, profile):
    """Clean Tavily query: drop the roadmap framing, keep goal context
    for topic questions so 'CSS' searches web-development CSS."""
    q = re.sub(r"(?i)^(in|from|on)\s+(my|the|this)\s+road ?map\s*[,:\-]?\s*",
               "", (msg or "").strip())
    q = re.sub(r"(?i)\b(in|from)\s+(my|the|this)\s+road ?map\b", "", q)
    q = re.sub(r"\s+", " ", q).strip(" ?")
    goal = (profile or {}).get("goal")
    if goal and _is_topic_question(msg) and goal.lower() not in q.lower():
        q = f"{q} ({goal})"
    # Roman Urdu real-time words get their English search terms too, so
    # Tavily returns usable sources and the answer stays in English.
    low = q.lower()
    for urdu, english in (
            ("wazir-e-azam", "prime minister of Pakistan"),
            ("wazir e azam", "prime minister of Pakistan"),
            ("sadar-e-pakistan", "president of Pakistan"),
            ("mausam", "weather"), ("aaj", "today"),
            ("taaza khabar", "latest news"), ("khabar", "news"),
            ("sona", "gold price"), ("qeemat", "price"),
            ("aabadi", "population"), ("kaun hai", "who is"),
            ("kya hai", "what is"),
            # Daily-life Roman Urdu: the trained model answers these
            # in broken Roman Urdu from its own training (verified
            # 2026-12-25), but from English live results it answers
            # in clean English — so give Tavily the English terms.
            ("neend", "sleep tips how to sleep better"),
            ("parhai", "study tips focus"), ("sehat", "health tips"),
            ("wazan", "weight loss tips"), ("khana", "food diet"),
            ("paisa", "money earning"), ("nokri", "job career"),
            ("kaam", "work job"), ("bachay", "children"),
            ("ghar", "home"), ("dard", "pain relief"),
            ("bukhar", "fever treatment"), ("thakan", "tiredness energy"),
            ("yaad", "memory improve"), ("dil nahi lagta", "motivation focus")):
        if urdu in low and english not in low:
            q = f"{q} ({english})"
    return q


# ---- answer length / format tuning -----------------------------------------
# Rule: the answer must match what was asked.
# A short question gets a short answer, "explain in detail" gets a
# proper detailed explanation, and everything else gets one clear short
# paragraph about that thing only — never a long essay for a small
# question, and never a one-liner when detail was asked for. The
# instruction rides with the user's message (not only the system
# prompt) because calls to our trained model replace the system prompt
# with the exact training prompt.
_DETAIL_CUES = (
    "in detail", "detailed", "explain fully", "full explanation",
    "step by step", "step-by-step", "complete guide", "everything about",
    "deep dive", "in depth", "in-depth", "with examples", "with example",
    "example ke sath", "examples ke sath", "tafseel", "detail me",
    "detail mein", "puri detail", "poori detail", "samjhao detail",
)
_SHORT_CUES = (
    "in short", "briefly", "short answer", "one line", "one-line",
    "just tell me", "sirf batao", "sirf ye batao", "mukhtasar",
    "short me", "short mein", "thora sa batao",
)


def _answer_length(msg):
    """'short' | 'normal' | 'detail' — how long the answer should be,
    judged from how the user asked, not from the topic."""
    low = (msg or "").strip().lower()
    if not low:
        return "short"
    if any(c in low for c in _SHORT_CUES):
        return "short"
    if any(c in low for c in _DETAIL_CUES):
        return "detail"
    if _is_small_talk(low) or _is_greeting(low) or _is_recall_question(msg):
        return "short"
    if re.search(r"\d\s*[-+*/x×]\s*\d", low):  # maths: answer + one line
        return "short"
    if re.search(r"\bhow many\b[^?]*\b(total|hours|days|weeks|minutes)\b",
                 low) and re.search(r"\d", low):
        return "short"
    words = low.strip("?!. ").split()
    # A small factual question ("What is CSS?", "Who is the PM of
    # Pakistan?", "Capital of France?") wants a small answer.
    if len(words) <= 9 and not re.search(
            r"\b(explain|how|why|difference|compare|tell me about)\b", low):
        return "short"
    return "normal"


def _length_instruction(msg):
    mode = _answer_length(msg)
    if mode == "short":
        return ("[Answer length: SHORT. Reply in clean simple English, "
                "1-2 short sentences only "
                "(about 40 words maximum). Answer exactly what was asked, "
                "explain just that thing, related information only. No "
                "long explanation, no headings, no bullet list.]")
    if mode == "detail":
        return ("[Answer length: DETAILED. The user asked for detail, so "
                "give a proper detailed explanation of about 180-250 "
                "words in clear simple English, in this format: first "
                "what it is, then how it works, then a simple example, "
                "then why it matters. Use short headings or numbered "
                "steps if that makes it clearer. Do not stop at 3-4 "
                "sentences. Stay on the asked topic only — related "
                "information only, no repetition, no unrelated talk.]")
    return ("[Answer length: NORMAL. Reply in one short paragraph of "
            "about 3-5 sentences (about 80-120 words). Explain the thing "
            "asked in plain clear English and give only related "
            "information. A short bullet list is fine only if it makes "
            "the answer clearer. Do not write a long essay.]")


def _fit_answer_length(text, mode):
    """Safety net under the prompt instruction: a SHORT answer that
    still came back long is cut to its first two sentences, and a
    NORMAL answer that rambled past ~200 words is cut at a sentence
    boundary. DETAILED answers are never cut."""
    t = (text or "").strip()
    if not t or mode == "detail":
        return t
    words = t.split()
    if mode == "short" and len(words) <= 60:
        return t
    if mode == "normal" and len(words) <= 200:
        return t
    sentences = re.split(r"(?<=[.!?])\s+", t)
    if mode == "short":
        kept = " ".join(sentences[:2]).strip()
        return kept or t
    kept, count = [], 0
    for s in sentences:
        kept.append(s)
        count += len(s.split())
        if count >= 150:
            break
    return " ".join(kept).strip() or t


def _dedupe_reply(text):
    """The model sometimes doubles its reply — the same sentence or
    paragraph twice. Keep each once, in order, and strip bare URLs
    (chat answers are plain English, never raw links)."""
    t = (text or "").strip()
    if not t:
        return t
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    paragraphs, seen_paras = [], set()
    for para in re.split(r"\n\s*\n", t):
        para = para.strip()
        if not para:
            continue
        key = re.sub(r"[^a-z0-9 ]", "", para.lower()).strip()
        if key and key in seen_paras:
            continue
        seen_paras.add(key)
        sentences, seen_sent = [], set()
        for sent in re.split(r"(?<=[.!?])\s+", para):
            sent = sent.strip()
            if not sent:
                continue
            skey = re.sub(r"[^a-z0-9 ]", "", sent.lower()).strip()
            # Only dedupe real sentences, not short headings/labels.
            if len(skey.split()) >= 4 and skey in seen_sent:
                continue
            seen_sent.add(skey)
            sentences.append(sent)
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs).strip()


_ROMAN_URDU_MARKERS = {
    "hai", "hain", "mujhe", "aap", "kya", "nahi", "aur", "bhi",
    "chahiye", "rakhen", "rakhein", "zyada", "raat", "kaun", "kahan",
    "kab", "kyun", "kaise", "mera", "meri", "aapka", "hota", "hoti",
    "karen", "karein", "karo", "den", "lein", "wala", "wali", "tor",
    "ghar", "waqt", "saaf", "khana", "neend", "aati", "jata", "jati",
    "raha", "rahi", "gaya", "gayi", "chahte", "sakta", "sakti",
    "bohat", "bahut", "thoda", "pehle", "baad", "phir", "agar",
    "lekin", "magar", "isliye", "kyunki", "apna", "apni", "unka",
    "inka", "yeh", "woh", "ye", "wo",
}


def _looks_roman_urdu(text):
    """Final chat format is clean English. The trained model sometimes
    answers a Roman Urdu question in broken Roman Urdu (verified on
    the model 2026-12-25: sleep question -> Roman Urdu nonsense).
    Two or more strong Roman Urdu marker words = not English."""
    words = re.findall(r"[a-z]+", (text or "").lower())
    hits = [w for w in words if w in _ROMAN_URDU_MARKERS]
    return len(set(hits)) >= 2


def _strip_question_echo(text, msg):
    """The model sometimes echoes the question back before answering
    ('Pakistan ke wazir-e-azam kaun hai? Ans: Shehbaz Sharif.' —
    verified on the model 2026-12-25). Drop the echoed question and
    any 'Ans:'/'Answer:' label so only the answer shows."""
    t = (text or "").strip()
    q = re.sub(r"[^a-z0-9 ]", "", (msg or "").lower()).strip()
    if t and q:
        first, sep, rest = t.partition("?")
        if sep and re.sub(r"[^a-z0-9 ]", "", first.lower()).strip() == q:
            t = rest.strip()
    t = re.sub(r"^(ans|answer|jawab)\s*:\s*", "", t, flags=re.I)
    return t.strip()


def _live_data_block(search):
    """Format Tavily results as the ONLY source for the answer."""
    lines = ["[Live web search results — answer the question ONLY from "
             "these results, in plain clear English, exactly what was "
             "asked, in your own words. Do not add facts that are not "
             "here, do not paste URLs or raw links, and do not repeat "
             "the same sentence twice. If the results do not answer "
             "it, say you cannot verify it right now.]"]
    if search.get("answer"):
        lines.append(f"Search summary: {search['answer']}")
    for r in search.get("results") or []:
        lines.append(f"- {r.get('title') or 'Source'}: {r.get('content') or ''} "
                     f"({r.get('url') or ''})")
    return "\n".join(lines)


async def _chat_reply(conn, profile, msg, provider_id=None, history=None):
    """One short LLM reply for a general question (the fast path: a single
    short call, never a multi-step roadmap call). Returns None when no
    provider is available or the call fails — the caller falls back to a
    canned reply. Never starts a roadmap."""
    # Daily-hours maths is answered by exact calculation, not the
    # model: it keeps forgetting the 7 days in a week (2 hours daily
    # x 7 weeks = "14 hours") even when given the result to copy
    # (verified on the model 2026-12-25). Short, exact, no guess.
    m_daily = re.search(
        r"(\d+(?:\.\d+)?)\s*(hours?|minutes?|mins?)\s*"
        r"(?:daily|a day|per day|each day|every day)", msg, re.I)
    m_weeks = re.search(r"(\d+(?:\.\d+)?)\s*weeks?", msg, re.I)
    if m_daily and m_weeks and "how many" in msg.lower():
        amount = float(m_daily.group(1))
        weeks = float(m_weeks.group(1))
        total_hours = amount * 7 * weeks
        if m_daily.group(2).lower().startswith("min"):
            total_hours = total_hours / 60
        return (f"{m_daily.group(1)} {m_daily.group(2)} a day x 7 days "
                f"x {m_weeks.group(1)} weeks = {total_hours:g} total "
                "hours.")
    # Live data first (Tavily search/extract) for real-time, external
    # and roadmap-topic questions — the model then answers FROM that
    # data in the right format instead of inventing. No key / no
    # results -> clean fallback: the model's own answer for general
    # questions, and never a guess for real-time facts.
    search = None
    if _needs_live_search(msg):
        try:
            search = await tavily_chat_search(
                conn, _search_query(msg, profile))
        except Exception:
            search = None
    if _is_realtime_question(msg) and not search:
        return _clean_fallback_reply(msg)
    try:
        available = llm_available(conn, provider_id)
    except Exception:
        available = False
    if not available:
        # No model, but live data came back: Tavily's own summary is a
        # real answer; without it the caller uses the canned reply.
        if search and search.get("answer"):
            return _fit_answer_length(_dedupe_reply(search["answer"]),
                                      _answer_length(msg))
        return None
    goal = (profile or {}).get("goal")
    system = (
        "You are Hunar, a friendly AI assistant and career roadmap coach. "
        "Understand the user's actual message and the conversation so far, then answer THAT. "
        "Answer any question they ask, on any topic, not only roadmaps. "
        "Understand English and Roman Urdu, but always reply in clean simple English. "
        "Use plain easy words. Match the answer length to the question: a short question gets a short answer "
        "(1-2 sentences), a normal question one short paragraph, and only when detail is asked a proper detailed "
        "explanation. Explain the thing asked, related information only, never a long essay for a small question. "
        "You also help build their profile and a day-by-day roadmap with videos, links and assignments. "
        "Never start building a roadmap unless the user explicitly asks for one, and never repeat a saved/generic line."
    )
    if goal:
        system += f" The user's goal is {goal}."
    # Known details ride with the user's message, NOT the system prompt:
    # calls to our trained model replace the system prompt with the exact
    # training prompt (llm._match_training_prompt), so anything put there
    # would be dropped. The training prompt stays byte-for-byte intact.
    # Only when the message is about the goal/roadmap or asks what the
    # user said earlier — on a general question the details line is the
    # trained model's roadmap trigger and it answers with JSON instead.
    details = (_known_details_line(profile, msg, history)
               if _details_relevant(msg) else "")
    # Answer-length instruction rides with the user message too, so the
    # trained model (whose system prompt is replaced by the training
    # prompt) also gets it — short question, short answer; detail
    # asked, detailed answer; Tavily data or not.
    length_mode = _answer_length(msg)
    length_note = _length_instruction(msg)
    user_msg = f"{details}\n\n{msg}" if details else msg
    if search:
        user_msg = f"{_live_data_block(search)}\n\nQuestion: {msg}"
    user_msg = f"{user_msg}\n\n{length_note}"
    # A recall question ("how many weeks did I say...?") needs one worked
    # example: with the details alone the trained model still slips into
    # roadmap-questioning mode (verified on the model 2026-12-25); with
    # this example exchange in front it answers from the details exactly.
    example = []
    if re.search(r"\bhow many\b[^?]*\b(total|hours|days|weeks|minutes)\b",
                 msg.lower()) and re.search(r"\d", msg):
        # Daily-hours maths: the model keeps forgetting the 7 days in
        # a week (2 hours x 7 weeks = "14 hours", verified 2026-12-25).
        # One worked example fixes the method.
        example = [
            {"role": "user", "content":
             "I study 1 hour daily for 4 weeks. How many total hours "
             "is that?"},
            {"role": "assistant", "content":
             "1 hour a day x 7 days x 4 weeks = 28 total hours."},
        ]
    if length_mode == "detail" and not _is_recall_question(msg):
        # One worked example of the detailed format: instruction alone
        # still got a 51-word answer from the trained model (verified
        # 2026-12-25); with this exchange in front it follows the
        # what/how/example/why structure at proper length.
        example = [
            {"role": "user", "content":
             "Explain HTML in detail with examples\n\n"
             + _length_instruction("Explain HTML in detail")},
            {"role": "assistant", "content":
             "What it is: HTML (HyperText Markup Language) is the "
             "standard language used to build the structure of a web "
             "page. Every website you open is made of HTML elements "
             "that tell the browser what each part of the page is — a "
             "heading, a paragraph, a link, an image or a form.\n\n"
             "How it works: You write tags in pairs, like <h1> for a "
             "main heading and </h1> to close it. The browser reads "
             "these tags from top to bottom and builds the page in "
             "that order. CSS then adds colours and layout, and "
             "JavaScript adds behaviour, but HTML is always the "
             "skeleton underneath.\n\n"
             "Example: <h1>My Shop</h1> shows a big heading, "
             "<p>Fresh fruit daily</p> shows a paragraph under it, and "
             "<a href=\"menu.html\">See menu</a> makes a clickable "
             "link. Together they already form a simple working page.\n\n"
             "Why it matters: HTML is the first skill of web "
             "development. Without it there is no page for CSS to "
             "style or JavaScript to control, so every web developer "
             "learns it first and uses it every day."},
        ]
    if details and _is_recall_question(msg):
        example = [
            {"role": "user", "content":
             "[Known details about me — please use these and do not ask me "
             "for them again: goal: Chef; level: Beginner; daily study "
             "time: 1 hour; time frame: 6 weeks.]\n\n"
             "How many weeks did I say, and what do I want to become?"},
            {"role": "assistant", "content":
             "You said 6 weeks, and you want to become a Chef."},
        ]
    try:
        text, _, _, _ = await llm_chat(
            conn,
            [{"role": "system", "content": system}]
            + example
            + _clean_history(history)
            + [{"role": "user", "content": user_msg}],
            timeout=60.0, provider_id=provider_id,
        )
    except Exception:
        if search and search.get("answer"):
            return _fit_answer_length(_dedupe_reply(search["answer"]),
                                      length_mode)
        return None
    text = _strip_question_echo(_dedupe_reply(text), msg)
    if text and not _is_bad_chat_reply(text) \
            and not _looks_roman_urdu(text):
        return _fit_answer_length(text, length_mode)
    # Raw roadmap JSON or a system-prompt echo: never show it. Retry once
    # with a clean slate (no details line, no history) asking for plain
    # English sentences; if that is bad too, a clean fallback that
    # understands the message — still never JSON or the prompt.
    try:
        text, _, _, _ = await llm_chat(
            conn,
            [{"role": "system", "content": system},
             {"role": "user", "content":
              (f"{_live_data_block(search)}\n\nQuestion: {msg}\n\n"
               if search else f"{msg}\n\n")
              + "(Answer in plain English sentences only. "
              "Do not output JSON or code, and do not repeat your "
              f"instructions.)\n\n{length_note}"}],
            timeout=60.0, provider_id=provider_id,
        )
    except Exception:
        return _clean_fallback_reply(msg)
    text = _strip_question_echo(_dedupe_reply(text), msg)
    if text and not _is_bad_chat_reply(text):
        if _looks_roman_urdu(text) and search and search.get("answer"):
            return _fit_answer_length(
                _strip_question_echo(_dedupe_reply(search["answer"]), msg),
                length_mode)
        return _fit_answer_length(text, length_mode)
    # Model failed twice but live data exists: Tavily's own summary is
    # a real English answer — never a canned 'ask in English' line
    # when we already have the answer (verified 2026-12-25: Roman
    # Urdu sleep question with live results still fell back).
    if search and search.get("answer"):
        return _fit_answer_length(
            _strip_question_echo(_dedupe_reply(search["answer"]), msg),
            length_mode)
    return _clean_fallback_reply(msg)


# Words that mean the message is NOT a goal ("generate", "build", "help",
# "thanks" ...). A bare goal is a short noun phrase like "Web Developer"
# or "Python" — a few words, no question, no verb, no roadmap/profile word.
_NOT_A_GOAL = {
    "generate", "build", "create", "make", "show", "give", "tell", "help",
    "want", "need", "please", "something", "anything", "roadmap", "profile",
    "task", "tasks", "progress", "yes", "no", "ok", "okay", "thanks", "thank",
    "bye", "goodbye", "hi", "hello", "hey", "salam", "start", "new", "chat",
}


def _looks_like_bare_goal(text):
    """A short non-greeting, non-question first message is the goal itself
    ('Web Developer', 'Python', 'Data Analyst') — save it instead of asking
    'What's your goal?' again. Returns the goal (title-cased) or None."""
    t = (text or "").strip().strip("!., ")
    if not t or len(t) > 40:
        return None
    if t.endswith("?") or _looks_like_question(t):
        return None
    if _is_greeting(t.lower()):
        return None
    words = [w for w in re.split(r"\s+", t.lower()) if w]
    if not 1 <= len(words) <= 4:
        return None
    if any(w.strip(".,!") in _NOT_A_GOAL for w in words):
        return None
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9 .&/+\\-]*$", t):
        return None
    return t.title() if (t.islower() or t.isupper()) else t


def _info_reply(conn, user_id, profile, low):
    """Answer an info request (progress / tasks / roadmap / profile).
    Returns a reply string, or None when the message is not an info request."""
    if "progress" in low:
        p = compute_progress(conn, user_id)
        if not p["total_days"]:
            return ("You don't have a roadmap yet, so there is no progress to show. "
                    "Say 'build my roadmap' and I'll create one for you.")
        return (f"You're on day {p['current_day']} of {p['total_days']} — {p['percent']}% done, "
                f"with a {p['streak']}-day streak. Keep going!")
    if "task" in low:
        t = build_today(conn, user_id)
        if not t.get("roadmap_slug") or not t["tasks"]:
            return ("You don't have a roadmap yet, so there are no tasks today. "
                    "Say 'build my roadmap' and I'll create one for you.")
        done_n = sum(1 for x in t["tasks"] if x["done"])
        return (f"Today is day {t['day']}: {t['day_title']}. You have {done_n} of {len(t['tasks'])} "
                f"tasks done. Your assignment: {t['assignment']['title']}")
    if "roadmap" in low or "road map" in low:
        # ONLY a genuine roadmap-info request is answered here ("show my
        # roadmap", "which day am I on?", "kitne din hue?"). A topic
        # question that merely mentions the roadmap ("In my roadmap,
        # what is CSS and what does it do?") must reach the model and
        # get the TOPIC explained — it used to get roadmap info back
        # instead of the answer (seen live 2026-12-25).
        genuine = (
            r"^(show|see|view|open|mera|my)?\s*(my\s+)?road ?map[?.! ]*$",
            r"\b(show|see|view|open|dikhao|dikhado|batao)\b[^?]*\broad ?map\b",
            r"\b(current roadmap|roadmap status|roadmap details|"
            r"roadmap info)\b",
            r"\b(which day|what day am i|kitne din|how many days|"
            r"days (left|done|completed)|din hue)\b",
            r"\bwhat is my roadmap\b",
            r"\bhow (long|many weeks) is my roadmap\b",
            r"\bmera roadmap (dikhao|batao|kya hai)\b",
            r"\btell me about my roadmap\b",
            r"\broad ?map (kaisa|kaise) chal\b",
        )
        if not any(re.search(p, low.strip()) for p in genuine):
            return None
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
    goal = (roadmap or {}).get("goal") or (profile or {}).get("goal") or ""
    duration = (roadmap or {}).get("duration") or ""
    total = (roadmap or {}).get("total_days") or 0
    what = f"Your {goal} roadmap" if goal else "Your roadmap"
    span = f" — {duration}" + (f" ({total} days)" if total else "") if duration else ""
    return {"reply": f"{what} is ready{span}. See it on the Roadmap page.{note}",
            "stage": "done", "roadmap_ready": True, "roadmap_slug": roadmap["slug"],
            "engaging_questions": _engaging_questions(profile)}


async def _run_turn(conn, user_id, msg, user, provider_id=None, history=None):
    """One state-machine turn. Returns the reply dict (same shape as the
    old POST /api/chat endpoint). Does not touch threads; the caller saves
    the turn to a thread."""
    low = msg.lower()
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

    # ---- goal / roadmap change ------------------------------------------
    # "Mera roadmap change karo, main Data Analyst banna chahta hun" /
    # "I want to become a Data Analyst, change my roadmap": update the
    # goal and build the NEW roadmap instead of keeping the old one.
    new_goal = _extract_goal(msg)
    wants_change = any(w in low for w in ("change", "switch", "badlo", "badal",
                                           "banna chahta", "banna chahti", "new goal"))
    if new_goal and wants_change and new_goal.lower() != (profile.get("goal") or "").lower():
        upsert_profile(conn, user_id, {"goal": new_goal})
        profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
        if profile_is_complete(profile):
            status, roadmap = await generate_roadmap_for_user(
                conn, user_id, new_goal, duration=extract_duration(msg),
                provider_id=provider_id)
            _set_state(conn, user_id, "done", FIELD_ORDER)
            out = _roadmap_done_reply(status, roadmap, profile)
            out["reply"] = f"Done — your goal is now {new_goal} and your new roadmap is ready. See it on the Roadmap page."
            return out
        nxt = _next_question(asked)
        _set_state(conn, user_id, "profile_q", asked)
        q = QUESTION_MAP[nxt] if nxt else QUESTION_MAP["level"]
        return {"reply": f"Done — your goal is now {new_goal}. {q}",
                "stage": "profile_q", "roadmap_ready": False,
                "roadmap_slug": None, "engaging_questions": []}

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
        if goal and goal.lower() != (profile.get("goal") or "").lower():
            upsert_profile(conn, user_id, {"goal": goal})
        # Timeframe stated in this very message wins ("3 months ka
        # roadmap bana do", "make my roadmap in six weeks").
        status, roadmap = await generate_roadmap_for_user(
            conn, user_id, goal, duration=extract_duration(msg), provider_id=provider_id)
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
        # A bare goal ("Web Developer") counts too.
        goal = _extract_goal(msg) or _looks_like_bare_goal(msg)
        if goal:
            upsert_profile(conn, user_id, {"goal": goal})
            profile = profile_to_dict(get_profile_row(conn, user_id)) or {}
            _set_state(conn, user_id, "profile_q", ["goal"])
            return {"reply": f"Great choice — {goal}! {QUESTION_MAP['level']}",
                    "stage": "profile_q", "roadmap_ready": False, "roadmap_slug": None,
                    "engaging_questions": []}
        # A general question as the first message gets an answer, then the
        # profile flow starts (the goal question is asked right after).
        if _looks_like_question(msg):
            ans = await _chat_reply(conn, profile, msg, provider_id, history)
            reply = (ans or _canned_reply(profile, msg))
            _set_state(conn, user_id, "profile_q", [])
            return {"reply": f"{reply} Now, {QUESTION_MAP['goal']}",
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
            ans = await _chat_reply(conn, profile, msg, provider_id, history)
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
            status, roadmap = await generate_roadmap_for_user(conn, user_id, profile.get("goal"), provider_id=provider_id)
            _set_state(conn, user_id, "done", FIELD_ORDER)
            return _roadmap_done_reply(status, roadmap, profile)

    # ---- info requests (progress / tasks / roadmap / profile) -----------
    info = _info_reply(conn, user_id, profile, low)
    if info is not None:
        return {"reply": info, "stage": stage, "roadmap_ready": False,
                "roadmap_slug": None, "engaging_questions": []}

    # ---- general question: one short LLM reply (fast), never a roadmap --
    ans = await _chat_reply(conn, profile, msg, provider_id, history)
    reply = ans or _canned_reply(profile, msg)
    return {"reply": reply, "stage": stage, "roadmap_ready": False,
            "roadmap_slug": None, "engaging_questions": []}

# ---- chat threads (persistent history) ------------------------------------

def _ensure_thread(conn, user_id):
    """The user's most recent thread (for the legacy /api/chat endpoint)."""
    row = conn.execute(
        "SELECT * FROM chat_threads WHERE user_id = ? ORDER BY updated_at DESC, id DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if row is not None:
        return dict(row)
    return create_thread(conn, user_id)


def _maybe_set_title(conn, user_id, thread_id, text):
    """Title a thread from its first meaningful (non-greeting) user message.
    Greetings ('Hello') do not make a good title, so they are skipped and the
    next real message titles the thread. Titles are unique per user."""
    thread = get_thread(conn, user_id, thread_id)
    if not thread or thread["title"] != "New chat":
        return None
    if _is_greeting(text.strip().lower()):
        return None
    title = unique_thread_title(conn, user_id, title_from_message(text))
    conn.execute("UPDATE chat_threads SET title = ? WHERE id = ?", (title, thread_id))
    conn.commit()
    return title


async def _post_to_thread(conn, user_id, thread_id, msg, user, provider_id=None, save_history=True):
    """Save the user message (so it is never lost), run one turn, then save
    the agent reply with the meta the frontend needs to re-render banners
    when the thread is restored. Returns the reply dict."""
    history = get_thread_messages(conn, thread_id)
    if save_history:
        add_message(conn, thread_id, "user", msg)
        _maybe_set_title(conn, user_id, thread_id, msg)
    reply = await _run_turn(conn, user_id, msg, user, provider_id, history)
    models = list_chat_models(conn)
    chosen = next((m for m in models if m["id"] == (provider_id or "")),
                  next((m for m in models if m["is_active"]), None))
    reply["model_label"] = chosen["label"] if chosen else "Hunar built-in"
    meta = {"stage": reply.get("stage"), "model_label": reply["model_label"],
            "roadmap_ready": bool(reply.get("roadmap_ready")),
            "roadmap_slug": reply.get("roadmap_slug")}
    if save_history:
        add_message(conn, thread_id, "agent", reply.get("reply", ""), meta)
    return reply



def _valid_provider_id(conn, provider_id):
    """Only admin-added/configured models may be chosen from chat.
    Returns the id, or None for the active provider. Raises 400 for
    anything not configured — never silently uses another model."""
    if not provider_id:
        return None
    pid = provider_id.strip().lower()
    if any(m["id"] == pid for m in list_chat_models(conn)):
        return pid
    raise HTTPException(status_code=400,
                        detail="That model is not configured. Pick a model added in the Admin Panel.")


@router.get("/models")
def chat_models(user: dict = Depends(get_current_user)):
    """Models for the chat model-switcher: only admin-added/configured."""
    conn = connect()
    try:
        return {"models": list_chat_models(conn)}
    finally:
        conn.close()

@router.post("")
async def chat(body: ChatIn, user: dict = Depends(get_current_user)):
    """Legacy chat endpoint — now backed by threads. Uses the user's most
    recent thread (creating one when there is none) and saves both messages."""
    msg = (body.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Empty message")
    user_id = user["id"]
    conn = connect()
    try:
        thread = _ensure_thread(conn, user_id)
        reply = await _post_to_thread(conn, user_id, thread["id"], msg, user, _valid_provider_id(conn, body.provider_id), body.save_history)
        return {**reply, "thread_id": thread["id"]}
    finally:
        conn.close()


@router.get("/threads")
def list_chat_threads(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        return {"threads": list_threads(conn, user["id"])}
    finally:
        conn.close()


@router.post("/threads")
def create_chat_thread(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        return create_thread(conn, user["id"])
    finally:
        conn.close()


@router.get("/threads/{thread_id}")
def get_chat_thread(thread_id: int, user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        thread = get_thread(conn, user["id"], thread_id)
        if thread is None:
            raise HTTPException(status_code=404, detail="Thread not found")
        thread["messages"] = get_thread_messages(conn, thread_id)
        return thread
    finally:
        conn.close()


@router.post("/threads/{thread_id}/messages")
async def send_chat_thread_message(thread_id: int, body: ChatIn,
                                   user: dict = Depends(get_current_user)):
    msg = (body.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Empty message")
    user_id = user["id"]
    conn = connect()
    try:
        thread = get_thread(conn, user_id, thread_id)
        if thread is None:
            raise HTTPException(status_code=404, detail="Thread not found")
        reply = await _post_to_thread(conn, user_id, thread_id, msg, user, _valid_provider_id(conn, body.provider_id), body.save_history)
        return {**reply, "thread_id": thread_id}
    finally:
        conn.close()


@router.delete("/threads/{thread_id}")
def delete_chat_thread(thread_id: int, user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        thread = get_thread(conn, user["id"], thread_id)
        if thread is None:
            raise HTTPException(status_code=404, detail="Thread not found")
        delete_thread(conn, user["id"], thread_id)
        return {"ok": True}
    finally:
        conn.close()


class ThreadRenameIn(BaseModel):
    title: str


@router.patch("/threads/{thread_id}")
def rename_chat_thread(thread_id: int, body: ThreadRenameIn,
                       user: dict = Depends(get_current_user)):
    """Rename a chat thread (edit its name in 'Your chats'). The title is
    made unique per user, like the auto-titles."""
    conn = connect()
    try:
        thread = get_thread(conn, user["id"], thread_id)
        if thread is None:
            raise HTTPException(status_code=404, detail="Thread not found")
        try:
            updated = rename_thread(conn, user["id"], thread_id, body.title or "")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        if updated is None:
            raise HTTPException(status_code=404, detail="Thread not found")
        return updated
    finally:
        conn.close()
