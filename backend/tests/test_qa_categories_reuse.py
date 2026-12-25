"""Expert QA: categories, link relevance, DB save/reuse/customise, chat.

- Physician/Chef/Data Science/Web Developer topics stay related, day
  titles never repeat the week heading, pool links/videos are
  topic-matched with real titles (never relabelled, never wrong-field).
- Tavily pick/cache/dead-link filters: relevance, homepage/channel
  rejection, goal-scoped cache, HEAD-404 confirmed by GET.
- Roadmaps save in the DB; an identical requirement reuses the saved
  copy, a different requirement customises/builds and saves its own.
- External real-time questions (Pakistan/outside, Roman Urdu too) go
  to live search, answers are clean English and never doubled.
Run: python backend/tests/test_qa_categories_reuse.py
"""
import asyncio
import os
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["NO_PROXY"] = "localhost,127.0.0.1"
os.environ["no_proxy"] = "localhost,127.0.0.1"

from app.groq import _FIELD_VIDEO_POOLS, build_template_roadmap  # noqa: E402
from app.search import _link_ok, _pick, _url_working, clean_roadmap_links  # noqa: E402
import app.search as search  # noqa: E402
from app.routers import chat as chat_mod  # noqa: E402


def _days(rm):
    return [d for m in rm["months"] for w in m["weeks"] for d in w["days"]]


def _weeks(rm):
    return [w for m in rm["months"] for w in m["weeks"]]


def test_categories_topics_and_titles():
    phys = clean_roadmap_links(
        build_template_roadmap("Physician", "Beginner", "2 months"))
    week_titles = " ".join(w["title"] for w in _weeks(phys)).lower()
    for word in ("anatomy", "physiology", "pharmacology", "patient"):
        assert word in week_titles, week_titles
    chef = clean_roadmap_links(
        build_template_roadmap("Chef", "Beginner", "2 months"))
    week_titles = " ".join(w["title"] for w in _weeks(chef)).lower()
    for word in ("knife", "kitchen", "cooking", "baking"):
        assert word in week_titles, week_titles
    for rm in (phys, chef):
        titles = [d["title"] for d in _days(rm)]
        assert len(set(titles)) == len(titles)
        for w in _weeks(rm):
            for d in w["days"]:
                # No week heading repeated as a day-title prefix, and
                # no wrong-field pool content on a non-tech roadmap.
                assert not d["title"].lower().startswith(
                    w["title"].lower() + ":"), d
                assert not d.get("video") and not d.get("links"), d
    for goal in ("Web Developer", "Data Science"):
        rm = clean_roadmap_links(
            build_template_roadmap(goal, "Beginner", "2 months"))
        titles = [d["title"] for d in _days(rm)]
        assert len(set(titles)) == len(titles), goal
        urls = [l["url"] for d in _days(rm) for l in d["links"]]
        urls += [d["video"]["url"] for d in _days(rm) if d.get("video")]
        assert len(urls) == len(set(urls)), goal  # no repeats
        assert any(d.get("video") for d in _days(rm)), goal
    # Seed alignment: a Machine Learning week must not carry Excel days,
    # a JavaScript week must not carry Git days.
    from app.seed import SPECS, build_roadmap
    for spec in SPECS:
        if spec[1] == "Data Scientist":
            rm = build_roadmap(*spec)
            ml_week = [w for w in _weeks(rm)
                       if "Machine Learning" in w["title"]][0]
            assert all("machine learning" in d["title"].lower()
                       for d in ml_week["days"]), ml_week
        if spec[1] == "Frontend Developer":
            rm = build_roadmap(*spec)
            js_week = [w for w in _weeks(rm)
                       if w["title"] == "JavaScript Basics"][0]
            assert all("javascript" in d["title"].lower()
                       for d in js_week["days"]), js_week


def test_pool_video_ids_valid():
    for field, pool in _FIELD_VIDEO_POOLS.items():
        for v in pool:
            m = re.search(r"v=([A-Za-z0-9_-]+)", v["url"])
            assert m and len(m.group(1)) == 11, (field, v)


def test_tavily_pick_relevance_and_shape():
    from app.groq import _topic_words
    results = [
        {"title": "Home", "url": "https://example.com/",
         "content": "anatomy"},
        {"title": "Some Channel", "url": "https://www.youtube.com/@chan",
         "content": "anatomy"},
        {"title": "Cooking show", "url": "https://example.com/cooking",
         "content": "recipes and knives"},
        {"title": "Human Anatomy Basics",
         "url": "https://example.com/anatomy-basics",
         "content": "anatomy of the human body"},
        {"title": "Anatomy Lecture 1",
         "url": "https://www.youtube.com/watch?v=abc12345678",
         "content": "anatomy lecture"},
        {"title": "Login", "url": "https://example.com/login",
         "content": "anatomy"},
    ]
    links, video = _pick(results, _topic_words("Anatomy fundamentals"))
    assert [l["url"] for l in links] == [
        "https://example.com/anatomy-basics"], links
    assert video and "watch?v=" in video["url"]


def test_link_ok_real_vs_disguised():
    # Real topic-matched Docker video on a DevOps day: keep.
    assert _link_ok("https://www.youtube.com/watch?v=pg19Z8LL06w",
                    "Docker Crash Course for Absolute Beginners "
                    "freeCodeCamp.org",
                    "DevOps Docker Basics Docker fundamentals", "DevOps")
    # Disguised relabelled HTML video on an Anatomy day: drop.
    assert not _link_ok("https://www.youtube.com/watch?v=UB1O30fR-EE",
                        "Anatomy fundamentals — freeCodeCamp.org tutorial "
                        "freeCodeCamp.org",
                        "Physician Human Anatomy Anatomy fundamentals",
                        "Physician")
    # Flutter video on a Data day: drop.
    assert not _link_ok("https://www.youtube.com/watch?v=VPvVD8t02U8",
                        "Flutter Course for Beginners freeCodeCamp.org",
                        "Data Science Window functions", "Data Science")


class _Resp:
    def __init__(self, status, url="https://example.com/page"):
        self.status_code = status
        self.url = url


class _Stream:
    def __init__(self, resp):
        self._resp = resp

    async def __aenter__(self):
        return self._resp

    async def __aexit__(self, *a):
        return False


class _Client:
    """HEAD 404 but GET 200 (Kaggle Learn behaviour, verified live)."""

    async def head(self, url, **kw):
        return _Resp(404, url)

    def stream(self, method, url, **kw):
        return _Stream(_Resp(200, url))

    async def get(self, url, **kw):
        return _Resp(401 if "G3e" in str(kw.get("params")) else 400)


def test_dead_link_check_get_confirms():
    search._WORKING_CACHE.clear()
    assert asyncio.run(_url_working(
        _Client(), "https://www.kaggle.com/learn/pandas")) is True
    # YouTube oEmbed 401 = embedding off, watch page opens: keep.
    assert asyncio.run(_url_working(
        _Client(), "https://www.youtube.com/watch?v=G3e-cpL7ofc")) is True
    # oEmbed 400 = invalid/dead video id: drop.
    assert asyncio.run(_url_working(
        _Client(), "https://www.youtube.com/watch?v=moBhzSC455oQ")) is False


def test_enrich_cache_scoped_by_goal():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE search_cache (topic TEXT PRIMARY KEY,"
                 " links_json TEXT, video_json TEXT, fetched_at TEXT)")
    queries = []

    async def fake_search_one(client, key, topic, goal="", context=""):
        queries.append((goal, context, topic))
        slug = goal.lower().replace(" ", "-")
        return ([{"label": f"{goal} safety guide",
                  "url": f"https://example.com/{slug}-safety"}], None)

    orig_key, orig_one = search.tavily_key, search._search_one
    orig_drop = search._drop_dead_links
    search.tavily_key = lambda conn: "test-key"
    search._search_one = fake_search_one
    search._drop_dead_links = lambda data: asyncio.sleep(0, result=data)
    try:
        def make(goal, week):
            return {"goal": goal, "months": [{"weeks": [
                {"week": 1, "title": week, "days": [
                    {"day": 1, "title": "Safety fundamentals",
                     "learn": [], "video": None, "links": []}]}]}]}

        chef = asyncio.run(search.enrich_roadmap_links(
            conn, make("Chef", "Kitchen Safety"), "Chef"))
        phys = asyncio.run(search.enrich_roadmap_links(
            conn, make("Physician", "Patient Safety"), "Physician"))
        # Same day title, different category: separate searches/links.
        assert len(queries) == 2, queries
        assert "chef" in _days(chef)[0]["links"][0]["url"]
        assert "physician" in _days(phys)[0]["links"][0]["url"]
        # Second identical request hits the cache, no new search.
        asyncio.run(search.enrich_roadmap_links(
            conn, make("Chef", "Kitchen Safety"), "Chef"))
        assert len(queries) == 2, queries
    finally:
        search.tavily_key, search._search_one = orig_key, orig_one
        search._drop_dead_links = orig_drop


def _temp_db():
    from app import db
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db.DB_PATH = path
    db.init_db()
    from app.seed import seed_library
    seed_library()
    return db


def _make_user(db, conn, name, profile):
    cur = conn.execute(
        "INSERT INTO users (name, email, password_hash, created_at)"
        " VALUES (?, ?, 'x', ?)", (name, f"{name}@example.com", db.now_iso()))
    uid = cur.lastrowid
    db.upsert_profile(conn, uid, profile)
    conn.commit()
    return uid


def test_db_save_reuse_and_customise():
    db = _temp_db()
    from app import services
    orig_avail = services.llm_available
    orig_enrich = services.enrich_roadmap_links
    services.llm_available = lambda conn, pid=None: False

    async def fake_enrich(conn, data, goal=""):
        return clean_roadmap_links(data, goal)

    services.enrich_roadmap_links = fake_enrich
    conn = db.connect()
    try:
        base = {"goal": "Web Developer", "level": "Beginner",
                "duration": "8 weeks", "time_per_day": "2 hours",
                "skills": [], "learning_style": "videos"}
        u1 = _make_user(db, conn, "u1", dict(base))
        status, rm1 = asyncio.run(services.generate_roadmap_for_user(
            conn, u1, "Web Developer"))
        assert status == "ready" and rm1["total_days"] == 56
        row = conn.execute("SELECT * FROM roadmaps WHERE slug = ?",
                           (rm1["slug"],)).fetchone()
        assert row is not None and row["is_library"] == 1  # saved in DB
        assert rm1["requirement"]["daily_minutes"] == 120
        n_rows = conn.execute(
            "SELECT COUNT(*) c FROM roadmaps").fetchone()["c"]

        # Bilkul same requirement: saved copy reused, no new row.
        u2 = _make_user(db, conn, "u2", dict(base))
        _, rm2 = asyncio.run(services.generate_roadmap_for_user(
            conn, u2, "Web Developer"))
        assert rm2["slug"] == rm1["slug"]
        assert conn.execute(
            "SELECT COUNT(*) c FROM roadmaps").fetchone()["c"] == n_rows

        # Different requirement (hours + skills + style): customised
        # new copy saved, first user's copy untouched.
        diff = dict(base, time_per_day="1 hour", skills=["HTML"],
                    learning_style="reading")
        u3 = _make_user(db, conn, "u3", diff)
        _, rm3 = asyncio.run(services.generate_roadmap_for_user(
            conn, u3, "Web Developer"))
        assert rm3["slug"] != rm1["slug"]
        assert conn.execute(
            "SELECT COUNT(*) c FROM roadmaps").fetchone()["c"] == n_rows + 1
        assert any("already know html" in " ".join(d.get("learn") or []).lower()
                   for d in _days(rm3))
        assert any(str(d.get("assignment", "")).startswith(
            "Read the links first") for d in _days(rm3))
        row1 = conn.execute("SELECT data FROM roadmaps WHERE slug = ?",
                            (rm1["slug"],)).fetchone()
        assert "already know html" not in row1["data"].lower()

        # Related-but-different goal: customised from the closest base,
        # titled/goaled for the asking user, saved as its own copy.
        u4 = _make_user(db, conn, "u4", dict(base, goal="Data Science"))
        _, rm4 = asyncio.run(services.generate_roadmap_for_user(
            conn, u4, "Data Science"))
        assert rm4["goal"] == "Data Science"
        assert rm4["title"] == "Data Science"
        assert rm4["total_days"] == 56

        # No related library match: template saved per requirement,
        # different durations never overwrite each other.
        u5 = _make_user(db, conn, "u5", dict(base, goal="Chef",
                                             duration="4 weeks"))
        s5, rm5 = asyncio.run(services.generate_roadmap_for_user(
            conn, u5, "Chef"))
        u6 = _make_user(db, conn, "u6", dict(base, goal="Chef",
                                             duration="8 weeks"))
        s6, rm6 = asyncio.run(services.generate_roadmap_for_user(
            conn, u6, "Chef"))
        assert s5 == s6 == "template"
        assert rm5["slug"] != rm6["slug"]
        assert rm5["total_days"] == 28 and rm6["total_days"] == 56
        for slug in (rm5["slug"], rm6["slug"]):
            assert conn.execute(
                "SELECT 1 FROM roadmaps WHERE slug = ?",
                (slug,)).fetchone()

        # Rule matcher traps: Java is not JavaScript, Data Science is
        # Data Scientist, not Data Analyst.
        assert services.find_library_matches(
            conn, "Java Developer")[0][0]["slug"] == "java"
        assert services.find_library_matches(
            conn, "Data Science")[0][0]["slug"] == "data-scientist"
        assert services.find_library_matches(conn, "Physician") == []
        assert services.find_library_matches(conn, "Chef") == []
    finally:
        services.llm_available = orig_avail
        services.enrich_roadmap_links = orig_enrich
        conn.close()


def test_chat_realtime_and_dedupe():
    for msg in ("Who is the prime minister of Pakistan?",
                "Pakistan ke wazir-e-azam kaun hai?",
                "gold price in Pakistan today",
                "weather in Lahore",
                "Aaj Pakistan me mausam kaisa hai?",
                "capital of France",
                "What is the population of Pakistan?",
                "latest news of Pakistan"):
        assert chat_mod._needs_live_search(msg), msg
    for msg in ("Who is the prime minister of Pakistan?",
                "gold price in Pakistan today",
                "weather in Lahore"):
        assert chat_mod._is_realtime_question(msg), msg
    assert not chat_mod._needs_live_search(
        "I want to become prime minister")
    q = chat_mod._search_query("Pakistan ke wazir-e-azam kaun hai?", {})
    assert "prime minister of Pakistan" in q, q
    doubled = ("The Prime Minister of Pakistan is Shehbaz Sharif. "
               "The Prime Minister of Pakistan is Shehbaz Sharif. "
               "See https://example.com/pm for more details here.")
    out = chat_mod._dedupe_reply(doubled)
    assert out.count("Shehbaz Sharif") == 1, out
    assert "http" not in out, out
    para = "First point is here now.\n\nFirst point is here now."
    assert chat_mod._dedupe_reply(para).count("First point") == 1
    # question echo + Ans: label stripped (real model output 2026-12-25)
    assert chat_mod._strip_question_echo(
        "Pakistan ke wazir-e-azam kaun hai? Ans: Shehbaz Sharif.",
        "Pakistan ke wazir-e-azam kaun hai?") == "Shehbaz Sharif."
    # Roman Urdu reply detection (real model output 2026-12-25)
    assert chat_mod._looks_roman_urdu(
        "Aam tor par saaf dhoop rakhen aur zyada khana nuqsan de raha hai.")
    assert not chat_mod._looks_roman_urdu(
        "The current prime minister of Pakistan is Shehbaz Sharif.")


def test_day_title_fragments_and_week_dedupe():
    from app.groq import clean_day_title, day_topic_title
    # proper topic mention kept, heading-repeat bug still cleaned
    assert clean_day_title("Key terms in Knife Skills",
                           "Knife Skills") == "Key terms in Knife Skills"
    assert clean_day_title("Knife Skills step by step",
                           "Knife Skills") == "Knife Skills step by step"
    assert clean_day_title("What is HTML: core concepts",
                           "What is HTML") == "HTML fundamentals"
    assert clean_day_title("Core concepts \u2014 What is HTML",
                           "What is HTML") == "HTML fundamentals"
    # brand casing preserved
    assert "javaScript" not in day_topic_title("JavaScript DOM", 4)
    assert "aPIs" not in day_topic_title("Backend APIs", 4)
    # one module spanning two weeks -> different week headings
    from app.llm import convert_trained_roadmap
    data = {"phases": [{"name": "P", "modules": [
        {"name": "Knife Skills", "why": "core"}]}]}
    rm = convert_trained_roadmap(data, "Chef", "Beginner", "2 weeks", 2)
    titles = [w["title"] for m in rm["months"] for w in m["weeks"]]
    assert len(titles) == 2 and titles[0] != titles[1], titles
    days = [d["title"] for m in rm["months"] for w in m["weeks"]
            for d in w["days"]]
    assert "Key terms in" not in days and "In practice" not in days, days


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all QA category/reuse tests passed")
