"""Converter tests: trained-model phases/modules JSON -> website
months/weeks/days structure. Run: python -m pytest backend/tests -q
or plain: python backend/tests/test_trained_roadmap_converter.py"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from app.llm import convert_trained_roadmap  # noqa: E402

# Exact reply shape from the verified 2026-12-23 server test
# (Product Manager, 7 weeks).
SAMPLE = {
    "summary": {"goal": "Product Manager", "level": "beginner",
                "daily_hours": 2, "timeframe_weeks": 7,
                "overview": "6 modules in order, about 98 hours in total."},
    "phases": [
        {"order": 1, "name": "Foundations", "duration_weeks": 3, "modules": [
            {"id": "1.1", "name": "Product Thinking and Users",
             "why": "This prepares you for real projects.", "duration_days": 11},
            {"id": "1.2", "name": "Market Research",
             "why": "Later modules build on it.", "duration_days": 10}]},
        {"order": 2, "name": "Core Skills", "duration_weeks": 2, "modules": [
            {"id": "2.1", "name": "Product Roadmap and Prioritisation",
             "why": "Employers expect this.", "duration_days": 7},
            {"id": "2.2", "name": "User Stories and Requirements",
             "why": "Basics into real work.", "duration_days": 7}]},
        {"order": 3, "name": "Build and Apply", "duration_weeks": 2, "modules": [
            {"id": "3.1", "name": "Metrics and Analytics",
             "why": "Core skill.", "duration_days": 7},
            {"id": "3.2", "name": "Launch and Stakeholder Communication",
             "why": "Core skill.", "duration_days": 7}]},
    ],
    "final_project": "Complete one real Product Manager project.",
}


def _days(rm):
    return [d for m in rm["months"] for w in m["weeks"] for d in w["days"]]


def test_exact_weeks_and_days():
    rm = convert_trained_roadmap(SAMPLE, "Product Manager", "Beginner",
                                  "7 weeks", 7)
    assert rm["total_days"] == 49
    weeks = [w for m in rm["months"] for w in m["weeks"]]
    assert len(weeks) == 7
    assert [w["week"] for w in weeks] == list(range(1, 8))
    days = _days(rm)
    assert len(days) == 49
    assert [d["day"] for d in days] == list(range(1, 50))


def test_every_day_complete_and_distinct():
    rm = convert_trained_roadmap(SAMPLE, "Product Manager", "Beginner",
                                  "7 weeks", 7)
    days = _days(rm)
    titles = [d["title"] for d in days]
    assert len(set(titles)) == len(titles)
    for d in days:
        assert d["learn"] and d["assignment"]
    # Product Manager is in no curated pool field: only genuinely
    # topic-matched pool entries may appear (the Analytics day), never
    # wrong-field HTML/Python/React pool content. Tavily fills the
    # rest when configured.
    from app.search import clean_roadmap_links
    clean_roadmap_links(rm)
    for d in _days(rm):
        labels = [l["label"] for l in d.get("links") or []]
        if d.get("video"):
            labels.append(d["video"]["title"])
        for label in labels:
            low = label.lower()
            assert not any(w in low for w in
                           ("html", "css", "python", "react", "pandas")), label
    assert days[-1]["assignment"] == SAMPLE["final_project"]


def test_rescales_to_asked_weeks():
    # Model said 7 weeks, user asked 4: converter must give exactly 4.
    rm = convert_trained_roadmap(SAMPLE, "Product Manager", "Beginner",
                                  "4 weeks", 4)
    assert rm["total_days"] == 28
    assert len(_days(rm)) == 28


def test_missing_duration_days_equal_split():
    data = {"phases": [{"name": "P", "modules": [
        {"name": "Alpha"}, {"name": "Beta"}, {"name": "Gamma"}]}]}
    rm = convert_trained_roadmap(data, "Tester", "Beginner", "6 weeks", 6)
    assert len(_days(rm)) == 42


def test_garbage_returns_none():
    assert convert_trained_roadmap({}, "X", "Beginner", "2 months", 8) is None
    assert convert_trained_roadmap({"phases": []}, "X", "Beginner",
                                    "2 months", 8) is None
    assert convert_trained_roadmap("nope", "X", "Beginner",
                                    "2 months", 8) is None


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all converter tests passed")
