"""Chat reply guard tests: raw roadmap JSON and system-prompt echoes
must never reach the user in chat (seen live 2026-12-25), the
known-details line must not ride with general questions, and
"build my road map" (two words) is a roadmap request.
Run: python backend/tests/test_chat_reply_guard.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.routers.chat import (  # noqa: E402
    _clean_fallback_reply, _clean_history, _details_relevant,
    _is_bad_chat_reply, _is_realtime_question, _wants_roadmap,
)

RAW_JSON = ('{"summary":{"goal":"Chemistry Scientist","level":"Beginner",'
            '"daily_hours":4,"timeframe_weeks":16},"phases":[{"order":1,'
            '"name":"Foundations","duration_weeks":6,"modules":[]}]}')
PROMPT_ECHO = ("I am Hunar, a friendly assistant and career coach. Answer "
               "every user question helpfully, whether it is about a "
               "roadmap or not. Reply in the user's language: Roman Urdu "
               "question, Roman Urdu answer; English question, English answer.")


def test_raw_roadmap_json_is_bad():
    assert _is_bad_chat_reply(RAW_JSON)
    assert _is_bad_chat_reply("```json\n" + RAW_JSON + "\n```")
    assert _is_bad_chat_reply('{"title":"X","months":[{"weeks":[]}]}')


def test_prompt_echo_is_bad():
    assert _is_bad_chat_reply(PROMPT_ECHO)


def test_clean_reply_is_good():
    assert not _is_bad_chat_reply(
        "I can't verify live information right now, so I won't guess.")
    assert not _is_bad_chat_reply("Sure! What is your goal?")
    assert not _is_bad_chat_reply(
        "You said 8 weeks, and you want to become a Web Developer.")


def test_details_only_when_relevant():
    # General questions: no details line (it triggers roadmap JSON).
    assert not _details_relevant("What is the current prime minister of Pakistan")
    assert not _details_relevant("Can you talk to me in roman urdu")
    assert not _details_relevant("What is the capital of France?")
    # Recall / goal / roadmap messages: details still ride along.
    assert _details_relevant("How many weeks did I say?")
    assert _details_relevant("What is my goal?")
    assert _details_relevant("How should I study for my roadmap?")


def test_road_map_two_words_is_roadmap_request():
    assert _wants_roadmap("now build my road map")
    assert _wants_roadmap("please create a road map for me")
    assert _wants_roadmap("build my roadmap")
    assert not _wants_roadmap("what is a roadmap?")
    assert not _wants_roadmap("what is the current prime minister of pakistan")


def test_poisoned_history_dropped():
    history = [
        {"role": "user", "content": "Now build my road map"},
        {"role": "agent", "content": RAW_JSON},
        {"role": "user", "content": "Can you talk to me in roman urdu"},
        {"role": "agent", "content": PROMPT_ECHO},
        {"role": "agent", "content": "Great goal. Shall I build it?"},
    ]
    cleaned = _clean_history(history)
    contents = [m["content"] for m in cleaned]
    assert RAW_JSON not in contents
    assert PROMPT_ECHO not in contents
    assert "Great goal. Shall I build it?" in contents


def test_fallbacks_are_clean_english():
    assert "Roman Urdu" in _clean_fallback_reply("Can you talk to me in roman urdu")
    pm = _clean_fallback_reply("What is the current prime minister of Pakistan")
    assert "won't guess" in pm and "{" not in pm


def test_realtime_questions_not_guessed():
    assert _is_realtime_question("What is the current prime minister of Pakistan")
    assert _is_realtime_question("latest news today")
    assert not _is_realtime_question("What is my current goal?")
    assert not _is_realtime_question("show my current roadmap")
    assert not _is_realtime_question("What is the capital of France?")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all guard tests passed")
