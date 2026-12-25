"""Answer length/format tuning (Muhammad, 2026-12-25).

- Short question -> short answer (1-2 sentences), detail asked ->
  detailed answer, everything else one short paragraph.
- The length instruction rides with the user message (trained model
  system prompt is replaced) and with Tavily live data too.
- A reply that still comes back far too long for a short/normal
  question is cut at a sentence boundary; detail is never cut.
Run: python backend/tests/test_chat_answer_length.py"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.routers import chat as chat_mod  # noqa: E402

PROFILE = {"goal": "Web Developer", "level": "Beginner",
           "time_per_day": "2 hours", "duration": "8 weeks"}


def test_length_classification():
    short = ("What is CSS?", "In my roadmap, what is CSS?",
             "Who is the current prime minister of Pakistan?",
             "Capital of France?", "What is 49 x 2?", "hi",
             "How many weeks did I say?",
             "Tell me in short what JavaScript is")
    for msg in short:
        assert chat_mod._answer_length(msg) == "short", msg
    detail = ("Explain CSS in detail", "Explain JavaScript functions "
              "step by step with examples",
              "CSS tafseel me samjhao",
              "Give me a complete guide to HTML")
    for msg in detail:
        assert chat_mod._answer_length(msg) == "detail", msg
    assert chat_mod._answer_length(
        "I study 2 hours daily for 7 weeks. How many total hours is "
        "that?") == "short"
    assert chat_mod._extract_goal(
        "I want to become a Data Analyst, change my goal") == \
        "Data Analyst"
    normal = ("Explain JavaScript functions",
              "What is the difference between HTML and CSS?",
              "How can I improve my sleep at night?",
              "Why should I learn Python first?")
    for msg in normal:
        assert chat_mod._answer_length(msg) == "normal", msg


def test_fit_answer_length():
    long_reply = " ".join(
        f"Sentence number {i} explains more and more about the topic."
        for i in range(1, 30))
    fitted = chat_mod._fit_answer_length(long_reply, "short")
    assert fitted.count(".") == 2 and len(fitted.split()) <= 60
    fitted = chat_mod._fit_answer_length(long_reply, "normal")
    assert 100 <= len(fitted.split()) <= 200
    # Detail is never cut; an already-short reply is untouched.
    assert chat_mod._fit_answer_length(long_reply, "detail") == long_reply
    assert chat_mod._fit_answer_length("CSS styles pages.", "short") == \
        "CSS styles pages."


def _run_chat(msg, search_result, model_reply):
    seen = {}

    async def fake_search(conn, query):
        seen["query"] = query
        return search_result

    async def fake_llm(conn, messages, timeout=60.0, provider_id=None):
        seen["messages"] = messages
        return model_reply, None, None, None

    orig = (chat_mod.tavily_chat_search, chat_mod.llm_chat,
            chat_mod.llm_available)
    chat_mod.tavily_chat_search = fake_search
    chat_mod.llm_chat = fake_llm
    chat_mod.llm_available = lambda conn, pid=None: True
    try:
        reply = asyncio.run(
            chat_mod._chat_reply(None, PROFILE, msg, None, []))
    finally:
        (chat_mod.tavily_chat_search, chat_mod.llm_chat,
         chat_mod.llm_available) = orig
    return reply, seen


def test_instruction_rides_with_message_and_tavily():
    search = {"answer": "CSS styles web pages.",
              "results": [{"title": "MDN CSS",
                           "url": "https://example.com/css",
                           "content": "CSS styles and lays out pages."}]}
    # Roadmap ke andar se sawal, "in my roadmap" ke baghair bhi.
    reply, seen = _run_chat("What is CSS?", search,
                            "CSS styles web pages — colours and layout.")
    sent = seen["messages"][-1]["content"]
    assert "Live web search results" in sent
    assert "Answer length: SHORT" in sent
    assert reply.startswith("CSS styles")

    # Detail manga to detail instruction, Tavily data ke sath bhi.
    long_detail = " ".join(
        f"Step {i} explains this part of CSS in full detail here."
        for i in range(1, 25))
    reply, seen = _run_chat("Explain CSS in detail with examples",
                            search, long_detail)
    sent = seen["messages"][-1]["content"]
    assert "Answer length: DETAILED" in sent
    assert reply == long_detail  # detail jawab kata nahi gaya


def test_long_reply_to_short_question_is_cut():
    long_reply = " ".join(
        f"Sentence {i} goes on and on about many unrelated things."
        for i in range(1, 20))
    reply, _ = _run_chat("What is CSS?", None, long_reply)
    assert len(reply.split()) <= 60 and reply.count(".") == 2


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all chat answer-length tests passed")
