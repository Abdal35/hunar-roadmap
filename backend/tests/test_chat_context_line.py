"""Context-line tests: known user details (goal/level/daily/time frame)
must ride with every chat call so the trained model stops re-asking
what the user already told it (fail verified 2026-12-24,
chat_followup_context). Run: python -m pytest backend/tests -q
or plain: python backend/tests/test_chat_context_line.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.routers.chat import _is_recall_question, _known_details_line  # noqa: E402

HISTORY = [
    {"role": "user",
     "content": "I am a beginner, I can study 2 hours daily for 8 weeks, "
                "and I want to become a Web Developer."},
    {"role": "agent",
     "content": "Great goal. Shall I make your 8-week Web Developer roadmap?"},
]
FOLLOW_UP = "How many weeks did I say I can study every day, and what do I want to become?"


def test_followup_details_from_chat():
    # Profile empty: details must still be recovered from the chat.
    line = _known_details_line({}, FOLLOW_UP, HISTORY)
    assert "goal: Web Developer" in line, line
    assert "level: Beginner" in line, line
    assert "daily study time: 2 hours" in line, line
    assert "time frame: 8 weeks" in line, line


def test_profile_wins_over_chat():
    profile = {"goal": "Data Analyst", "level": "Intermediate",
               "time_per_day": "1 hour", "duration": "3 months",
               "skills": ["Excel", "SQL"]}
    line = _known_details_line(profile, FOLLOW_UP, HISTORY)
    assert "goal: Data Analyst" in line, line
    assert "level: Intermediate" in line, line
    assert "daily study time: 1 hour" in line, line
    assert "time frame: 3 months" in line, line
    assert "already knows: Excel, SQL" in line, line
    assert "Web Developer" not in line, line


def test_nothing_known_no_line():
    # Questioning must still happen when details really are missing.
    assert _known_details_line({}, "Hello", []) == ""
    assert _known_details_line(None, "I want a roadmap", []) == ""


def test_unrelated_duration_not_injected():
    line = _known_details_line({}, "My exam is in 2 days, what is Python?", [])
    assert "time frame" not in line, line


def test_minutes_daily():
    line = _known_details_line(
        {}, "I can study 30 minutes daily, I want to learn Python", [])
    assert "daily study time: 30 minutes" in line, line


def test_recall_question_detection():
    assert _is_recall_question(FOLLOW_UP)
    assert _is_recall_question("What is my goal?")
    assert not _is_recall_question("I want a roadmap, please help me.")
    assert not _is_recall_question("What is Python?")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all context-line tests passed")
