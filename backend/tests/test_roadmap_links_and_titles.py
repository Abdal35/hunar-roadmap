"""Roadmap day titles + link relevance.

Muhammad's test found: (1) day titles repeated the week heading
("What is HTML: core concepts"), (2) a Physician roadmap carried
HTML/Python pool links, some dead. Day title = that day's own topic
only; unknown-field goals get no pool links/video; wrong-field,
homepage/channel, duplicate and dead links are filtered.
Run: python backend/tests/test_roadmap_links_and_titles.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.groq import (build_template_roadmap, links_for_day,  # noqa: E402
                      resource_for_goal, video_for_day)
from app.llm import convert_trained_roadmap  # noqa: E402
import app.search as search  # noqa: E402
from app.search import clean_roadmap_links  # noqa: E402


def _weeks(rm):
    return [w for m in rm["months"] for w in m["weeks"]]


def test_day_titles_never_include_week_heading():
    sample = {"summary": {"goal": "Web Developer"}, "phases": [
        {"name": "Foundations", "modules": [
            {"name": "What is HTML", "why": "x", "duration_days": 7},
            {"name": "CSS Layout and Responsive Design", "why": "y",
             "duration_days": 7}]}]}
    rm = convert_trained_roadmap(sample, "Web Developer", "Beginner",
                                 "2 weeks", 2)
    for w in _weeks(rm):
        for d in w["days"]:
            assert not d["title"].lower().startswith(w["title"].lower()), d
            assert w["title"].lower() not in d["title"].lower(), d
    titles = [d["title"] for w in _weeks(rm) for d in w["days"]]
    assert len(set(titles)) == len(titles)
    assert titles[0] == "HTML fundamentals"


def test_physician_gets_no_tech_pool_links():
    assert video_for_day("Physician", 1) is None
    assert links_for_day("Physician", 1) == []
    assert resource_for_goal("Physician") == {"video": None, "links": []}
    # "scientist" alone must not pull the data pool
    assert video_for_day("Chemistry Scientist", 1) is None
    rm = build_template_roadmap("Physician", "Beginner", "2 weeks")
    for w in _weeks(rm):
        for d in w["days"]:
            assert not d.get("video") and not d.get("links")
            assert w["title"].lower() not in d["title"].lower()


def test_web_developer_keeps_related_links():
    assert video_for_day("Web Developer", 1)
    assert links_for_day("Web Developer", 1)
    rm = build_template_roadmap("Web Developer", "Beginner", "2 weeks")
    clean_roadmap_links(rm)
    day1 = _weeks(rm)[0]["days"][0]
    assert day1["video"] and day1["links"]


def test_clean_removes_wrong_and_dead_shape_links():
    old = {"goal": "Physician", "months": [{"weeks": [
        {"week": 1, "title": "Human Anatomy Basics", "days": [
            {"day": 1, "title": "Human Anatomy Basics: core concepts",
             "learn": ["Anatomy"],
             "video": {"title": "Anatomy fundamentals — freeCodeCamp.org tutorial",
                       "source": "freeCodeCamp.org",
                       "url": "https://www.youtube.com/watch?v=UB1O30fR-EE"},
             "links": [
                 {"label": "MDN - Heading elements",
                  "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/heading_elements"},
                 {"label": "Python tutorial",
                  "url": "https://docs.python.org/3/tutorial/introduction.html"},
                 {"label": "Anatomy overview",
                  "url": "https://example.com/anatomy"}]},
            {"day": 2, "title": "Key terms in Anatomy", "learn": ["Anatomy"],
             "video": {"title": "Human anatomy lecture", "source": "YouTube",
                       "url": "https://www.youtube.com/watch?v=abc123"},
             "links": [{"label": "Home", "url": "https://example.com/"},
                       {"label": "Channel",
                        "url": "https://www.youtube.com/@SomeChannel"},
                       {"label": "Anatomy overview",
                        "url": "https://example.com/anatomy"}]},
        ]}]}]}
    clean_roadmap_links(old)
    days = _weeks(old)[0]["days"]
    assert days[0]["title"] == "Anatomy fundamentals"  # week heading gone
    assert days[0]["video"] is None                    # disguised HTML video
    assert [l["label"] for l in days[0]["links"]] == ["Anatomy overview"]
    assert days[1]["video"]                            # related video kept
    assert days[1]["links"] == []                      # home/channel/dup gone


def test_enrich_without_key_drops_dead_links():
    # No Tavily key -> key-free fallback runs; mock it empty here so
    # this test stays about dead-link dropping, not live search.
    search.tavily_key = lambda conn: ""
    search._ddg_search = lambda client, q, max_results=8: \
        asyncio.sleep(0, result=[])
    data = {"goal": "Physician", "months": [{"weeks": [
        {"week": 1, "title": "Anatomy", "days": [
            {"day": 1, "title": "Anatomy fundamentals", "learn": [],
             "video": None,
             "links": [{"label": "Dead",
                        "url": "https://example.com/no-such-page-404xyz"}]}]}]}]}
    out = asyncio.run(search.enrich_roadmap_links(object(), data, "Physician"))
    assert _weeks(out)[0]["days"][0]["links"] == []


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all roadmap link/title tests passed")
