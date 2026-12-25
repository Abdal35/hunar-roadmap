"""Topic-question routing, Tavily-in-chat, and exact-match reuse.

- "In my roadmap, what is CSS?" must reach the model (topic answer),
  never the roadmap-info route.
- External/real-time questions are answered from Tavily live data
  when configured (mocked here); without data, real-time questions
  get a clean no-guess fallback.
- A saved roadmap is reused instantly ONLY on exact goal + level +
  weeks + daily time; any difference is not an exact match.
Run: python backend/tests/test_tavily_chat_and_reuse.py"""
import asyncio
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.routers import chat as chat_mod  # noqa: E402
from app.services import find_exact_roadmap  # noqa: E402

PROFILE = {"goal": "Web Developer", "level": "Beginner",
           "time_per_day": "2 hours", "duration": "8 weeks"}


class _Row(dict):
    __getitem__ = dict.__getitem__


def _conn_with_roadmap():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE roadmaps (slug TEXT PRIMARY KEY, title TEXT, goal TEXT,"
        " level TEXT, duration TEXT, total_days INTEGER, description TEXT,"
        " data TEXT, is_library INTEGER, times_used INTEGER,"
        " created_by TEXT, created_at TEXT)")
    data = {"slug": "web-developer-beginner-8-weeks-2-hours-ai",
            "title": "Web Developer Roadmap", "goal": "Web Developer",
            "level": "Beginner", "duration": "8 weeks", "total_days": 56,
            "time_per_day": "2 hours", "months": []}
    conn.execute(
        "INSERT INTO roadmaps VALUES (?,?,?,?,?,?,?,?,1,0,'user:1','')",
        (data["slug"], data["title"], data["goal"], data["level"],
         data["duration"], 56, "", json.dumps(data)))
    conn.commit()
    return conn


def test_topic_question_not_info_route():
    conn = _conn_with_roadmap()
    # No user_roadmaps table needed: topic questions return None
    # before any DB lookup of the current roadmap.
    for msg in ("in my roadmap, what is css and what does it do?",
                "what is css in my roadmap?",
                "explain javascript functions in my roadmap"):
        assert chat_mod._info_reply(conn, 1, PROFILE, msg) is None, msg
    assert chat_mod._is_topic_question("In my roadmap, what is CSS?")
    assert not chat_mod._details_relevant("In my roadmap, what is CSS?")


def test_genuine_info_still_info():
    conn = _conn_with_roadmap()
    conn.execute("CREATE TABLE user_roadmaps (user_id INTEGER PRIMARY KEY,"
                 " roadmap_slug TEXT, current_day INTEGER, started_at TEXT)")
    conn.execute("INSERT INTO user_roadmaps VALUES (1, ?, 3, '')",
                 ("web-developer-beginner-8-weeks-2-hours-ai",))
    for msg in ("show my roadmap", "mera roadmap dikhao",
                "which day am i on in my roadmap?", "my roadmap"):
        out = chat_mod._info_reply(conn, 1, PROFILE, msg)
        assert out and "Web Developer Roadmap" in out, (msg, out)


def test_needs_live_search():
    assert chat_mod._needs_live_search(
        "What is the current prime minister of Pakistan?")
    assert chat_mod._needs_live_search("In my roadmap, what is CSS?")
    assert chat_mod._needs_live_search("How can I improve my sleep?")
    assert not chat_mod._needs_live_search("How many weeks did I say?")
    assert not chat_mod._needs_live_search("hi")
    assert not chat_mod._needs_live_search("what is 49 x 2?")


def _run_chat(msg, search_result, model_reply):
    """_chat_reply with Tavily + model mocked; returns (reply, seen)."""
    seen = {}

    async def fake_search(conn, query):
        seen["query"] = query
        return search_result

    async def fake_llm(conn, messages, timeout=60.0, provider_id=None):
        seen["messages"] = messages
        return model_reply, None, None, None

    orig_search = chat_mod.tavily_chat_search
    orig_llm = chat_mod.llm_chat
    orig_avail = chat_mod.llm_available
    chat_mod.tavily_chat_search = fake_search
    chat_mod.llm_chat = fake_llm
    chat_mod.llm_available = lambda conn, pid=None: True
    try:
        reply = asyncio.run(
            chat_mod._chat_reply(None, PROFILE, msg, None, []))
    finally:
        chat_mod.tavily_chat_search = orig_search
        chat_mod.llm_chat = orig_llm
        chat_mod.llm_available = orig_avail
    return reply, seen


def test_realtime_answered_from_tavily_data():
    search = {"answer": "Shehbaz Sharif is the Prime Minister of Pakistan.",
              "results": [{"title": "PM Office", "url": "https://example.com/pm",
                           "content": "Shehbaz Sharif is the current Prime "
                                      "Minister of Pakistan."}]}
    reply, seen = _run_chat(
        "What is the current prime minister of Pakistan?", search,
        "The current Prime Minister of Pakistan is Shehbaz Sharif.")
    assert reply == "The current Prime Minister of Pakistan is Shehbaz Sharif."
    sent = seen["messages"][-1]["content"]
    assert "Live web search results" in sent
    assert "Shehbaz Sharif" in sent and "example.com/pm" in sent


def test_realtime_no_key_clean_fallback():
    reply, seen = _run_chat(
        "What is the current prime minister of Pakistan?", None,
        "should never be used")
    assert "won't guess" in reply
    assert "messages" not in seen  # model never asked to guess


def test_topic_question_uses_live_data():
    search = {"answer": "CSS styles web pages.",
              "results": [{"title": "MDN CSS", "url": "https://example.com/css",
                           "content": "CSS is used to style and lay out "
                                      "web pages."}]}
    reply, seen = _run_chat(
        "In my roadmap, what is CSS and what does it do?", search,
        "CSS is what makes your web pages look good — colours, layout "
        "and spacing.")
    assert reply.startswith("CSS is what makes")
    assert "css" in seen["query"].lower()
    assert "roadmap" not in seen["query"].lower().split("(")[0]


def test_exact_match_only():
    conn = _conn_with_roadmap()
    hit = find_exact_roadmap(conn, "Web Developer", "Beginner",
                             "8 weeks", "2 hours")
    assert hit is not None and hit["slug"].endswith("-ai")
    # Any requirement difference -> no exact reuse.
    assert find_exact_roadmap(conn, "Web Developer", "Beginner",
                              "8 weeks", "1 hour") is None
    assert find_exact_roadmap(conn, "Web Developer", "Beginner",
                              "6 weeks", "2 hours") is None
    assert find_exact_roadmap(conn, "Web Developer", "Intermediate",
                              "8 weeks", "2 hours") is None
    assert find_exact_roadmap(conn, "Data Analyst", "Beginner",
                              "8 weeks", "2 hours") is None
    # Same daily time written differently still matches exactly.
    assert find_exact_roadmap(conn, "web developer", "beginner",
                              "8 weeks", "120 minutes") is not None


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all tavily-chat/reuse tests passed")
