"""Hold-out test for the ML roadmap matcher vs the rule-based matcher.

Uses ~30 goal paraphrases that were written FRESH for this test — they
are NOT in the generated training set (the script verifies that
programmatically, lowercased, and refuses to count any phrase that is).
The set includes the known hard cases from the prototype ("I want to
make websites", "I want to write blogs and articles", "build iphone
apps", "teach me how to edit videos for youtube").

The rule-based baseline runs against a temporary SQLite DB seeded with
the same 34 library roadmaps (so it sees exactly what the app sees);
the real backend/hunar.db is never touched.

Usage (from the backend directory, with the backend venv python):
    python scripts/test_matcher.py
"""
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ml_matcher import match_goal  # noqa: E402
from app.seed import SPECS  # noqa: E402
from app.services import find_library_matches  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "..", "app", "ml_training_data.json")

# (goal phrase, expected roadmap slug) — written fresh, NOT from the
# generator's templates, so they are genuinely unseen.
HOLDOUT = [
    ("I want to make websites", "web-developer"),
    ("I want to write blogs and articles", "content-writing"),
    ("build iphone apps", "ios"),
    ("teach me how to edit videos for youtube", "video-editing"),
    ("I want to learn how to hack", "cyber-security"),
    ("help me get a job in data science", "data-scientist"),
    ("I want to create mobile games", "game-development"),
    ("teach me to design logos", "graphic-design"),
    ("I want to learn how to invest in crypto", "blockchain"),
    ("how can I rank my website on Google", "seo"),
    ("I want to build an online store", "ecommerce"),
    ("teach me to write SQL queries", "sql"),
    ("I want to automate tasks with Python", "python"),
    ("how to deploy apps on AWS", "aws-cloud"),
    ("I want to make Android apps", "android"),
    ("I want to pick up React", "react"),
    ("I want to run JavaScript on a server", "nodejs"),
    ("how to manage a product team", "product-management"),
    ("I want to design better app screens", "ui-ux-designer"),
    ("teach me digital ads", "digital-marketing"),
    ("I want to build a WordPress site", "wordpress"),
    ("I want to do both frontend and backend", "full-stack-developer"),
    ("I want to code in C plus plus", "cpp"),
    ("I want to build server-side apps", "backend-developer"),
    ("how to do data engineering", "data-engineering"),
    ("I want to become an AI engineer", "ai-engineer"),
    ("I want to learn CI/CD pipelines", "devops"),
    ("I want to make apps with Dart", "flutter"),
    ("how to make apps with React Native", "react-native"),
    ("I want to write Java code", "java"),
]


def _temp_library_conn():
    """A throwaway DB with the 34 library roadmaps (slug/title/goal only,
    which is all find_library_matches reads)."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE roadmaps (slug TEXT, title TEXT, goal TEXT, "
        "level TEXT, duration TEXT, is_library INTEGER)")
    for spec in SPECS:
        slug, title, goal, level, duration, _w, _d = spec
        conn.execute(
            "INSERT INTO roadmaps VALUES (?,?,?,?,?,1)",
            (slug, title, goal, level, duration))
    return conn


def main():
    with open(DATA_PATH, encoding="utf-8") as f:
        training = json.load(f)
    # Verify the hold-out phrases are genuinely unseen (lowercased).
    seen = set()
    for phrases in training.values():
        for p in phrases:
            seen.add(p.lower())
    leaked = [(g, e) for g, e in HOLDOUT if g.lower() in seen]
    if leaked:
        print(f"WARNING: {len(leaked)} hold-out phrase(s) ARE in the "
              f"training set and are excluded from the score:")
        for g, e in leaked:
            print(f"  leaked: {g!r} -> {e}")
    usable = [(g, e) for g, e in HOLDOUT if g.lower() not in seen]

    conn = _temp_library_conn()
    ml_ok = 0
    rules_ok = 0
    print(f"\nHold-out: {len(usable)} phrases "
          f"({len(HOLDOUT) - len(usable)} excluded as leaked)")
    print(f"{'goal':45s} {'expected':20s} {'ML':20s} {'rules':20s}")
    for goal, expected in usable:
        ml = match_goal(goal)
        ml_slug = ml[0] if ml else None
        ml_conf = ml[1] if ml else 0.0
        rules = find_library_matches(conn, goal)
        rules_slug = rules[0][0]["slug"] if rules else None
        ml_hit = ml_slug == expected
        rules_hit = rules_slug == expected
        ml_ok += ml_hit
        rules_ok += rules_hit
        mark_ml = "OK " if ml_hit else "MISS"
        mark_r = "OK " if rules_hit else "MISS"
        print(f"{goal[:44]:45s} {expected:20s} "
              f"{mark_ml}{str(ml_slug):14s}({ml_conf:.2f}) "
              f"{mark_r}{str(rules_slug):14s}")
    print(f"\nML matcher:    {ml_ok}/{len(usable)} correct")
    print(f"Rule matcher:  {rules_ok}/{len(usable)} correct")
    print(f"Prototype (before, 16 paraphrases, no paraphrase training): "
          f"ML 12/16, rules 6/16")


if __name__ == "__main__":
    main()
