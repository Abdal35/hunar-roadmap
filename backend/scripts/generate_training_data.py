"""Generate a LARGE synthetic training set for the ML roadmap matcher.

There is no public dataset of hundreds of thousands of roadmaps, so the
training set is generated from our own 34 library roadmaps (backend/app/
seed.py SPECS). Per roadmap we combine:

  * ~30 paraphrase templates  ("I want to learn {k}", "teach me {k}", ...)
  * keywords extracted from the roadmap's title / goal / week titles, plus
    a small hand-written synonym list per roadmap (for words the seed text
    lacks, e.g. "iphone" -> iOS, "websites" -> web-developer)
  * level suffixes  ("", "for beginners", "from scratch", ...)
  * duration suffixes that match the roadmap's duration
    ("", "in 2 months", "in 8 weeks", ...)

The cross product is deduplicated and saved to
backend/app/ml_training_data.json, grouped by roadmap slug. The file is
the training data the trainer reads; this script is the reproducible
source — re-running it regenerates the exact same set (no randomness).

Usage (from the backend directory, with the backend venv python):
    python scripts/generate_training_data.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.seed import SPECS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(HERE, "..", "app", "ml_training_data.json")

# --- paraphrase templates (the {k} is the goal keyword / phrase) ----------
TEMPLATES = [
    "I want to learn {k}",
    "teach me {k}",
    "how to become a {k}",
    "{k} course",
    "learn {k} from scratch",
    "I want to be a {k}",
    "{k} for beginners",
    "start learning {k}",
    "{k} tutorial",
    "{k} roadmap",
    "guide me to learn {k}",
    "I want to master {k}",
    "help me learn {k}",
    "I want to study {k}",
    "best way to learn {k}",
    "how do I learn {k}",
    "can you teach me {k}",
    "I am interested in {k}",
    "I want to get into {k}",
    "beginner {k} course",
    "complete {k} guide",
    "learn {k} online",
    "I want to start {k}",
    "{k} for complete beginners",
    "how to start {k}",
    "I want to build a career in {k}",
    "teach me {k} step by step",
    "{k} learning path",
    "I want to understand {k}",
    "show me how to learn {k}",
]

# --- suffixes ---------------------------------------------------------------
LEVEL_SUFFIXES = ["", "for beginners", "from scratch",
                  "for intermediates", "for advanced learners"]

# duration suffixes, only the ones that fit the roadmap's own duration
DURATION_SUFFIXES = {
    "1 month": ["", "in 1 month", "in 4 weeks"],
    "2 months": ["", "in 2 months", "in 8 weeks"],
    "3 months": ["", "in 3 months", "in 12 weeks"],
}

# --- words that are too generic to use as a goal keyword -------------------
# (they appear in many roadmaps, so a phrase built on them alone would be
# ambiguous — e.g. "I want to learn design" could be web, graphic or UI/UX)
STOPWORDS = {
    "basics", "basic", "introduction", "intro", "fundamentals", "complete",
    "guide", "course", "tutorial", "tutorials", "learn", "learning",
    "project", "projects", "portfolio", "final", "review", "setup",
    "practice", "practical", "step", "steps", "part", "parts", "deep",
    "dive", "real", "world", "best", "practices", "advanced", "beginner",
    "beginners", "intermediate", "master", "mastering", "essential",
    "essentials", "key", "concepts", "concept", "techniques", "technique",
    "skills", "skill", "tools", "tool", "work", "works", "case", "study",
    "studies", "capstone", "publishing", "deployment", "testing", "test",
    "tests", "monitoring", "logging", "cloud", "working", "build",
    "building", "create", "creating", "using", "use", "used", "with",
    "and", "for", "the", "how", "what", "why", "your", "our", "into",
    "from", "this", "that", "these", "those", "you", "get", "getting",
    "start", "starting", "understand", "understanding", "explore",
    "exploring", "discover", "discovering", "overview", "summary", "wrap",
    "up", "next", "level", "levels", "path", "paths", "journey",
    "roadmap", "roadmaps", "career", "careers", "job", "jobs", "interview",
    "interviews", "preparation", "prep", "exam", "exams", "certification",
    "certifications", "certificate", "certificates", "developer",
    "developers", "engineer", "engineers", "designer", "designers",
    "analyst", "analysts", "scientist", "scientists", "manager",
    "managers", "development", "design", "designing", "data",
    "hands", "on", "in", "of", "a", "an", "to", "be", "is", "are", "it",
    "its", "as", "by", "or", "my", "me", "i", "am", "do", "can", "please",
    "help", "want", "like", "need", "new", "more", "all", "any", "one",
    "two", "first", "second", "third", "month", "months", "week", "weeks",
    "day", "days", "year", "years", "time", "way", "ways", "thing",
    "things", "something", "anything", "everything", "nothing", "much",
    "many", "some", "few", "every", "each", "both", "either", "neither",
    "only", "just", "also", "very", "really", "actually", "well", "even",
    "still", "already", "yet", "now", "then", "here", "there", "where",
    "when", "which", "who", "whom", "whose", "should", "would", "could",
    "will", "shall", "may", "might", "must", "let", "lets", "make", "makes",
    "made", "take", "takes", "took", "give", "gives", "gave", "go", "goes",
    "went", "come", "comes", "came", "see", "sees", "saw", "know", "knows",
    "knew", "think", "thinks", "thought", "feel", "feels", "felt", "find",
    "finds", "found", "keep", "keeps", "kept", "let", "lets", "put", "puts",
    "set", "sets", "run", "runs", "ran", "try", "tries", "tried", "ask",
    "asks", "asked", "show", "shows", "showed", "tell", "tells", "told",
    "speak", "speaks", "spoke", "talk", "talks", "talked", "listen",
    "listens", "listened", "read", "reads", "write", "writes", "wrote",
    "watch", "watches", "watched", "play", "plays", "played",
}

# Short tokens that ARE meaningful (kept even though they are < 3 chars).
KEEP_SHORT = {"ai", "seo", "sql", "js", "ml", "cpp", "c#", "ux", "ui", "3d"}

# --- per-roadmap synonyms: words users say that the seed text lacks --------
# (key = roadmap slug, value = extra keyword phrases to add)
SYNONYMS = {
    "web-developer": ["website", "websites", "webpage", "web page", "web pages",
                      "web site", "frontend", "front-end", "front end",
                      "make websites", "build websites", "create websites",
                      "design websites", "web development"],
    "frontend-developer": ["front end", "frontend", "front-end",
                           "client side", "web development"],
    "backend-developer": ["back end", "backend", "back-end", "server side",
                          "rest api", "server", "backend development"],
    "full-stack-developer": ["full stack", "full-stack", "mern", "mean",
                             "full stack development"],
    "python": ["python programming", "coding in python", "py"],
    "javascript": ["js", "javascript programming", "vanilla js"],
    "data-analyst": ["analytics", "data analysis", "excel", "dashboard"],
    "data-scientist": ["data science", "statistics", "pandas", "numpy"],
    "machine-learning": ["ml", "ai", "artificial intelligence",
                         "machine learning models"],
    "ai-engineer": ["llm", "chatgpt", "gpt", "large language models",
                    "generative ai", "genai"],
    "devops": ["ci/cd", "cicd", "docker", "kubernetes", "devops engineer"],
    "aws-cloud": ["amazon web services", "ec2", "s3", "lambda", "cloud computing"],
    "cyber-security": ["hack", "hacking", "hacker", "ethical hacking",
                       "cyber", "cybersecurity", "infosec"],
    "flutter": ["dart", "flutter app", "flutter development"],
    "react-native": ["react native app", "mobile app with react"],
    "ui-ux-designer": ["ux", "user experience", "user interface", "figma",
                       "wireframe", "ui design", "ux design", "screens",
                       "screen", "app screens", "mobile screens",
                       "app design"],
    "digital-marketing": ["ads", "advertising", "social media",
                          "facebook ads", "instagram marketing", "google ads"],
    "sql": ["database", "databases", "mysql", "postgres", "queries", "query",
            "sql queries"],
    "java": ["java programming", "spring", "spring boot"],
    "cpp": ["c plus plus", "cplusplus", "c++ programming"],
    "react": ["reactjs", "react js", "react development"],
    "nodejs": ["node", "node js", "express", "express js", "server",
               "server-side"],
    "graphic-design": ["logos", "logo", "canva", "photoshop", "illustrator",
                       "graphic designer"],
    "video-editing": ["videos", "video", "edit videos", "video editor",
                      "youtube videos", "reels"],
    "content-writing": ["blogs", "blog", "blogging", "write blogs",
                        "write articles", "articles", "copywriting",
                        "content writer"],
    "seo": ["google", "ranking", "rank", "search engine", "search engine optimization"],
    "blockchain": ["crypto", "bitcoin", "cryptocurrency", "ethereum", "web3",
                   "smart contract"],
    "wordpress": ["wordpress site", "wp", "wordpress website"],
    "android": ["android app", "kotlin", "android development"],
    "ios": ["iphone", "ipad", "apple", "swift", "xcode", "ios app",
            "iphone app", "ios development"],
    "game-development": ["games", "game", "unity", "2d games", "3d games",
                         "game dev", "game developer"],
    "data-engineering": ["etl", "spark", "pipelines", "data pipeline",
                         "data pipelines", "big data"],
    "product-management": ["product manager", "pm", "product owner"],
    "ecommerce": ["shop", "store", "online store", "shopify",
                  "selling online", "dropshipping", "e-commerce"],
}


def _clean_token(tok: str) -> str:
    """Normalise one token the same way the matcher does (see ml_matcher)."""
    return tok


def extract_keywords(slug: str, title: str, goal: str, week_titles) -> list:
    """Keywords for one roadmap: the title/goal as phrases, distinctive
    single words from title + goal + week titles, plus the manual synonyms
    for this roadmap. Returned sorted and deduplicated."""
    kws = set()
    # Full title / goal as phrases (users say them exactly).
    for phrase in (title, goal):
        p = phrase.strip().lower()
        if p:
            kws.add(p)
    # Title with Developer -> Development / Designer -> Design.
    low = title.lower()
    if low.endswith(" developer"):
        kws.add(low[: -len(" developer")] + " development")
    if low.endswith(" designer"):
        kws.add(low[: -len(" designer")] + " design")
    # Single distinctive words from title + goal + week titles.
    text = " ".join([title, goal] + list(week_titles))
    text = text.lower().replace("c++", "cpp").replace("node.js", "nodejs")
    text = text.replace("ui/ux", "ui ux").replace("ci/cd", "cicd")
    for tok in re.split(r"[^a-z0-9]+", text):
        if not tok:
            continue
        if len(tok) < 3 and tok not in KEEP_SHORT:
            continue
        if tok in STOPWORDS:
            continue
        kws.add(tok)
    # Manual synonyms (words users say that the seed text lacks).
    for syn in SYNONYMS.get(slug, []):
        kws.add(syn.lower())
    # Drop any keyword that is itself a stopword phrase.
    kws = {k for k in kws if k and k not in STOPWORDS}
    return sorted(kws)


def generate() -> dict:
    """Returns {slug: [phrase, ...]} — deduplicated, sorted for stability."""
    data = {}
    total = 0
    for spec in SPECS:
        slug, title, goal, level, duration, week_titles, _detailed = spec
        keywords = extract_keywords(slug, title, goal, week_titles)
        dur_suffixes = DURATION_SUFFIXES.get(duration, [""])
        phrases = set()
        # The title / goal themselves are valid goal phrasings.
        phrases.add(title)
        phrases.add(goal)
        for tmpl in TEMPLATES:
            for kw in keywords:
                base = tmpl.format(k=kw)
                for lev in LEVEL_SUFFIXES:
                    for dur in dur_suffixes:
                        phrase = base
                        if lev:
                            phrase = phrase + " " + lev
                        if dur:
                            phrase = phrase + " " + dur
                        phrases.add(phrase)
        data[slug] = sorted(phrases)
        total += len(data[slug])
        print(f"  {slug:22s} keywords={len(keywords):3d}  phrases={len(data[slug]):6d}")
    print(f"TOTAL examples: {total}")
    return data


def main():
    print("Generating training data from the 34 library roadmaps ...")
    data = generate()
    total = sum(len(v) for v in data.values())
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    size_mb = os.path.getsize(OUT_PATH) / 1e6
    print(f"Saved {total} examples to {OUT_PATH} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
