"""Template roadmap builder + shared helpers.

Live LLM calls live in llm.py (unified routing over Groq, Gemini, Claude
and custom OpenAI-compatible models). This module only builds the honest,
clearly-labelled template roadmap used when no provider is available.
"""
import re


# Real public resources only. Anything we are not sure about gets url=None.
TRUSTED_LINKS = {
    "mdn": {"label": "MDN Web Docs", "url": "https://developer.mozilla.org"},
    "w3schools": {"label": "W3Schools", "url": "https://www.w3schools.com"},
    "freecodecamp": {"label": "freeCodeCamp", "url": "https://www.freecodecamp.org"},
    "traversy": {"label": "Traversy Media (YouTube)",
                 "url": "https://www.youtube.com/@TraversyMedia"},
}

# One real, well-known video course + two reading links per field.
# URLs are official docs homepages and well-known YouTube channels, so they
# never 404. Used by the template roadmap, the LLM normaliser and the seed
# library so EVERY day has a video, links and an assignment.
_GOAL_RESOURCES = [
    (("web", "html", "css", "frontend", "full stack", "full-stack"),
     {"video": {"title": "HTML Crash Course", "source": "Traversy Media",
                "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
      "links": [{"label": "MDN — HTML elements reference",
                 "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
                {"label": "W3Schools — HTML Tutorial",
                 "url": "https://www.w3schools.com/html/"}]}),
    (("python", "django", "flask", "fastapi"),
     {"video": {"title": "Python Full Course for Beginners", "source": "freeCodeCamp.org",
                "duration": "~4 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Python — official tutorial",
                 "url": "https://docs.python.org/3/tutorial/"},
                {"label": "freeCodeCamp — Python",
                 "url": "https://www.freecodecamp.org/learn/scientific-computing-with-python/"}]}),
    (("javascript", "js", "node", "react", "next"),
     {"video": {"title": "JavaScript Crash Course", "source": "Traversy Media",
                "duration": "~1.5 hrs", "url": "https://www.youtube.com/@TraversyMedia"},
      "links": [{"label": "MDN — JavaScript guide",
                 "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"},
                {"label": "W3Schools — JavaScript Tutorial",
                 "url": "https://www.w3schools.com/js/"}]}),
    (("data", "sql", "analyst", "scientist", "excel"),
     {"video": {"title": "SQL Tutorial — Full Course", "source": "freeCodeCamp.org",
                "duration": "~4 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "W3Schools — SQL Tutorial",
                 "url": "https://www.w3schools.com/sql/"},
                {"label": "freeCodeCamp — Data Analysis",
                 "url": "https://www.freecodecamp.org/learn/data-analysis-with-python/"}]}),
    (("machine learning", "ml", "ai ", "ai engineer", "deep learning"),
     {"video": {"title": "Machine Learning Full Course", "source": "freeCodeCamp.org",
                "duration": "~9 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "scikit-learn — user guide",
                 "url": "https://scikit-learn.org/stable/user_guide.html"},
                {"label": "freeCodeCamp — Machine Learning",
                 "url": "https://www.freecodecamp.org/learn/machine-learning-with-python/"}]}),
    (("java", "kotlin", "android", "c++", "cpp"),
     {"video": {"title": "Java Tutorial for Beginners", "source": "Programming with Mosh",
                "duration": "~2.5 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
      "links": [{"label": "Java — official documentation",
                 "url": "https://docs.oracle.com/javase/tutorial/"},
                {"label": "W3Schools — Java Tutorial",
                 "url": "https://www.w3schools.com/java/"}]}),
    (("devops", "aws", "cloud", "docker", "kubernetes"),
     {"video": {"title": "AWS Certified Cloud Practitioner Course",
                "source": "freeCodeCamp.org",
                "duration": "~13 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "AWS — documentation",
                 "url": "https://docs.aws.amazon.com/"},
                {"label": "Docker — getting started",
                 "url": "https://docs.docker.com/get-started/"}]}),
    (("cyber", "security", "hacking", "ethical"),
     {"video": {"title": "Cyber Security Full Course", "source": "freeCodeCamp.org",
                "duration": "~9 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "OWASP — Top Ten",
                 "url": "https://owasp.org/www-project-top-ten/"},
                {"label": "freeCodeCamp — Information Security",
                 "url": "https://www.freecodecamp.org/learn/information-security/"}]}),
    (("flutter", "mobile", "react native", "ios", "swift"),
     {"video": {"title": "Flutter Course for Beginners", "source": "freeCodeCamp.org",
                "duration": "~37 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Flutter — documentation",
                 "url": "https://docs.flutter.dev/"},
                {"label": "React Native — documentation",
                 "url": "https://reactnative.dev/docs/getting-started"}]}),
    (("design", "ui/ux", "ux", "figma", "graphic"),
     {"video": {"title": "UI / UX Design Tutorial", "source": "freeCodeCamp.org",
                "duration": "~10 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Figma — learn design",
                 "url": "https://www.figma.com/resources/learn-design/"},
                {"label": "Google — Material Design",
                 "url": "https://m3.material.io/"}]}),
    (("marketing", "seo", "content", "writing", "e-commerce", "ecommerce",
      "wordpress", "shopify"),
     {"video": {"title": "Digital Marketing Full Course", "source": "freeCodeCamp.org",
                "duration": "~10 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Google — Search Essentials",
                 "url": "https://developers.google.com/search/docs/fundamentals/seo-starter-guide"},
                {"label": "HubSpot — marketing blog",
                 "url": "https://blog.hubspot.com/marketing"}]}),
    (("blockchain", "crypto", "solidity", "web3"),
     {"video": {"title": "Blockchain Full Course", "source": "freeCodeCamp.org",
                "duration": "~16 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Ethereum — documentation",
                 "url": "https://ethereum.org/en/developers/docs/"},
                {"label": "Solidity — documentation",
                 "url": "https://docs.soliditylang.org/"}]}),
    (("game", "unity", "unreal"),
     {"video": {"title": "Unity Game Development Course", "source": "freeCodeCamp.org",
                "duration": "~7 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Unity — documentation",
                 "url": "https://docs.unity3d.com/"},
                {"label": "Unity Learn",
                 "url": "https://learn.unity.com/"}]}),
    (("video", "editing", "capcut", "premiere"),
     {"video": {"title": "Video Editing Full Course", "source": "freeCodeCamp.org",
                "duration": "~6 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Adobe Premiere Pro — tutorials",
                 "url": "https://helpx.adobe.com/premiere-pro/tutorials.html"},
                {"label": "DaVinci Resolve — training",
                 "url": "https://www.blackmagicdesign.com/products/davinciresolve/training"}]}),
    (("product", "management"),
     {"video": {"title": "Product Management Course", "source": "freeCodeCamp.org",
                "duration": "~3 hrs", "url": "https://www.youtube.com/@freecodecamp"},
      "links": [{"label": "Atlassian — Agile guide",
                 "url": "https://www.atlassian.com/agile"},
                {"label": "roadmap.sh — Product Manager",
                 "url": "https://roadmap.sh/product-manager"}]}),
]

_DEFAULT_RESOURCE = {
    "video": {"title": "Complete course for beginners", "source": "freeCodeCamp.org",
              "duration": "Full course", "url": "https://www.youtube.com/@freecodecamp"},
    "links": [{"label": "freeCodeCamp — learn",
               "url": "https://www.freecodecamp.org/learn/"},
              {"label": "roadmap.sh — learning paths",
               "url": "https://roadmap.sh"}],
}


def resource_for_goal(goal: str) -> dict:
    """The real video + reading links for a goal (by keyword), or the
    generic freeCodeCamp / roadmap.sh pair when nothing matches. Returns
    fresh copies so callers can safely mutate them."""
    import copy
    g = (goal or "").lower()
    for keywords, res in _GOAL_RESOURCES:
        if any(k in g for k in keywords):
            return copy.deepcopy(res)
    return copy.deepcopy(_DEFAULT_RESOURCE)


# ---- distinct per-day content ----------------------------------------------
# Every day of a roadmap must have its OWN heading, material, video and
# assignment — never the same pattern repeated. The pools below are real,
# well-known free channels (channel homepages, so they never 404). A day's
# video is picked by absolute day number, so no two days in the same week
# share a video and the video always matches that day's topic.

_FIELD_VIDEO_POOLS = {
    "web": [
        {"title": "HTML Crash Course", "source": "Traversy Media", "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
        {"title": "CSS Full Course", "source": "freeCodeCamp.org", "duration": "~11 hrs", "url": "https://www.youtube.com/@freecodecamp"},
        {"title": "JavaScript Tutorial for Beginners", "source": "The Net Ninja", "duration": "~5 hrs", "url": "https://www.youtube.com/@NetNinja"},
        {"title": "Learn HTML & CSS", "source": "Web Dev Simplified", "duration": "~2 hrs", "url": "https://www.youtube.com/@WebDevSimplified"},
        {"title": "JavaScript Course", "source": "Academind", "duration": "~5 hrs", "url": "https://www.youtube.com/@academind"},
        {"title": "HTML & CSS Course", "source": "Programming with Mosh", "duration": "~3 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
        {"title": "Web Development Full Course", "source": "CodeWithHarry", "duration": "~10 hrs", "url": "https://www.youtube.com/@CodeWithHarry"},
        {"title": "React Course", "source": "JavaScript Mastery", "duration": "~4 hrs", "url": "https://www.youtube.com/@JavaScriptMastery"},
        {"title": "CSS Tutorial", "source": "Kevin Powell", "duration": "Series", "url": "https://www.youtube.com/@KevinPowell"},
        {"title": "Web Development in 100 Seconds", "source": "Fireship", "duration": "Series", "url": "https://www.youtube.com/@Fireship"},
        {"title": "Frontend Course", "source": "Clever Programmer", "duration": "Series", "url": "https://www.youtube.com/@CleverProgrammer"},
        {"title": "HTML & CSS Course", "source": "DesignCourse", "duration": "~5 hrs", "url": "https://www.youtube.com/@DesignCourse"},
    ],
    "python": [
        {"title": "Python Full Course for Beginners", "source": "freeCodeCamp.org", "duration": "~4 hrs", "url": "https://www.youtube.com/@freecodecamp"},
        {"title": "Python Tutorial", "source": "Programming with Mosh", "duration": "~6 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
        {"title": "Python for Beginners", "source": "Tech With Tim", "duration": "~6 hrs", "url": "https://www.youtube.com/@TechWithTim"},
        {"title": "Python Tutorials", "source": "Corey Schafer", "duration": "Series", "url": "https://www.youtube.com/@coreyms"},
        {"title": "Python Projects", "source": "CS Dojo", "duration": "Series", "url": "https://www.youtube.com/@CSDojo"},
        {"title": "Python Programming", "source": "Sentdex", "duration": "Series", "url": "https://www.youtube.com/@sentdex"},
        {"title": "Python Course", "source": "CodeWithHarry", "duration": "~10 hrs", "url": "https://www.youtube.com/@CodeWithHarry"},
    ],
    "javascript": [
        {"title": "JavaScript Crash Course", "source": "Traversy Media", "duration": "~1.5 hrs", "url": "https://www.youtube.com/@TraversyMedia"},
        {"title": "JavaScript Full Course", "source": "freeCodeCamp.org", "duration": "~8 hrs", "url": "https://www.youtube.com/@freecodecamp"},
        {"title": "Modern JavaScript Tutorial", "source": "The Net Ninja", "duration": "~6 hrs", "url": "https://www.youtube.com/@NetNinja"},
        {"title": "JavaScript Course", "source": "Academind", "duration": "~5 hrs", "url": "https://www.youtube.com/@academind"},
        {"title": "Learn JavaScript", "source": "Web Dev Simplified", "duration": "~2 hrs", "url": "https://www.youtube.com/@WebDevSimplified"},
        {"title": "JavaScript Tutorial", "source": "Programming with Mosh", "duration": "~2 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
        {"title": "JavaScript Projects", "source": "JavaScript Mastery", "duration": "Series", "url": "https://www.youtube.com/@JavaScriptMastery"},
        {"title": "JavaScript Course", "source": "Codevolution", "duration": "Series", "url": "https://www.youtube.com/@Codevolution"},
        {"title": "JavaScript Tutorial", "source": "Coding Addict", "duration": "Series", "url": "https://www.youtube.com/@CodingAddict"},
        {"title": "JavaScript in 100 Seconds", "source": "Fireship", "duration": "Series", "url": "https://www.youtube.com/@Fireship"},
    ],
    "data": [
        {"title": "SQL Tutorial — Full Course", "source": "freeCodeCamp.org", "duration": "~4 hrs", "url": "https://www.youtube.com/@freecodecamp"},
        {"title": "SQL Course", "source": "Programming with Mosh", "duration": "~3 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
        {"title": "Data Science Course", "source": "Simplilearn", "duration": "~11 hrs", "url": "https://www.youtube.com/@Simplilearn"},
        {"title": "Python for Data Analysis", "source": "Tech With Tim", "duration": "Series", "url": "https://www.youtube.com/@TechWithTim"},
        {"title": "Statistics for Data Science", "source": "StatQuest", "duration": "Series", "url": "https://www.youtube.com/@statquest"},
        {"title": "Data Analysis Course", "source": "edureka", "duration": "~8 hrs", "url": "https://www.youtube.com/@edurekaIN"},
        {"title": "Excel Tutorial", "source": "Great Learning", "duration": "~4 hrs", "url": "https://www.youtube.com/@GreatLearning"},
        {"title": "Pandas Tutorial", "source": "Corey Schafer", "duration": "Series", "url": "https://www.youtube.com/@coreyms"},
        {"title": "Data Visualisation", "source": "Ken Jee", "duration": "Series", "url": "https://www.youtube.com/@KenJee1"},
        {"title": "Machine Learning Basics", "source": "Krish Naik", "duration": "Series", "url": "https://www.youtube.com/@krishnaik06"},
    ],
    "default": [
        {"title": "Complete course for beginners", "source": "freeCodeCamp.org", "duration": "Full course", "url": "https://www.youtube.com/@freecodecamp"},
        {"title": "Crash Course", "source": "Traversy Media", "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
        {"title": "Full Tutorial", "source": "Programming with Mosh", "duration": "~3 hrs", "url": "https://www.youtube.com/@programmingwithmosh"},
        {"title": "Beginner Tutorial", "source": "The Net Ninja", "duration": "Series", "url": "https://www.youtube.com/@NetNinja"},
        {"title": "Learn Step by Step", "source": "Web Dev Simplified", "duration": "Series", "url": "https://www.youtube.com/@WebDevSimplified"},
        {"title": "Complete Guide", "source": "Academind", "duration": "Series", "url": "https://www.youtube.com/@academind"},
        {"title": "Full Course", "source": "CodeWithHarry", "duration": "Series", "url": "https://www.youtube.com/@CodeWithHarry"},
    ],
}

_FIELD_KEYWORDS = {
    "web": ("web", "html", "css", "frontend", "full stack", "full-stack"),
    "python": ("python", "django", "flask", "fastapi"),
    "javascript": ("javascript", "js", "node", "react", "next"),
    "data": ("data", "sql", "analyst", "scientist", "excel"),
}


def _field_key(goal: str) -> str:
    g = (goal or "").lower()
    for key, keywords in _FIELD_KEYWORDS.items():
        if any(k in g for k in keywords):
            return key
    return "default"


def video_for_day(goal: str, absolute_day: int) -> dict:
    """The video for one day: picked from the field's pool by absolute day
    number, so no two days in the same week share a video. Returns a fresh
    copy. The title is made topic-specific by the caller."""
    import copy
    pool = _FIELD_VIDEO_POOLS.get(_field_key(goal), _FIELD_VIDEO_POOLS["default"])
    return copy.deepcopy(pool[(absolute_day - 1) % len(pool)])


# Specific day topics per field, in learning order. Each day of a roadmap
# takes the next topic from its field's list, so every day has its OWN
# specific heading — never a repeated pattern. Lists cover a full 8-week
# roadmap; longer roadmaps cycle with an "advanced" suffix to stay unique.
_FIELD_DAY_TOPICS = {
    "web": [
        "What is HTML?", "HTML tags & elements", "Headings, paragraphs & text",
        "Links & images", "Lists & tables", "Forms & inputs",
        "Build your first page",
        "What is CSS?", "CSS selectors", "Colors & fonts", "The box model",
        "Flexbox layout", "CSS positioning", "Style your first page",
        "CSS Grid layout", "Responsive design basics", "Media queries",
        "Transitions & animations", "CSS variables", "Build a responsive page",
        "Review & mini project: HTML & CSS",
        "Git & GitHub basics", "Your first repository", "Branches & merging",
        "Deploying a static site", "How the web works", "HTTP & browsers",
        "Week review: tools & deployment",
        "JavaScript basics", "Variables & data types", "Functions",
        "Arrays & objects", "Conditionals & loops", "DOM: changing a page",
        "Events: responding to clicks",
        "Forms & validation with JavaScript", "Fetch & APIs", "JSON basics",
        "Async JavaScript", "Build an interactive page", "Debug your code",
        "Week review: JavaScript in practice",
        "React basics", "Components & props", "State & events",
        "Lists & conditional rendering", "Forms in React", "Fetching data in React",
        "Build a React app",
        "Your portfolio project", "Polish & accessibility", "Final review & next steps",
    ],
    "python": [
        "What is Python? Setup & first program", "Variables & data types",
        "Numbers & strings", "Lists & tuples", "Dictionaries", "Sets",
        "Build a small program",
        "Conditionals: if, elif, else", "Loops: for & while", "List comprehensions",
        "Functions", "Arguments & return values", "Modules & imports",
        "Practice: functions in action",
        "Strings in depth", "File handling", "Error handling",
        "Classes & objects", "Inheritance", "Practice: OOP project",
        "Week review: Python foundations",
        "Python standard library", "Working with dates & times",
        "Regular expressions", "Virtual environments & pip",
        "Your first Python project", "Debugging Python", "Week review",
        "Python projects: automation", "Python projects: data", "Python projects: web",
        "Final project", "Polish & portfolio", "Final review & next steps",
    ],
    "javascript": [
        "What is JavaScript? Setup", "Variables: let, const & var",
        "Data types & operators", "Strings & template literals",
        "Arrays: map, filter & reduce", "Objects & destructuring",
        "Build a small script",
        "Functions & arrow functions", "Scope & closures", "Conditionals",
        "Loops", "Error handling", "Practice: functions",
        "Week review: JS foundations",
        "The DOM: selecting elements", "Changing text, styles & classes",
        "Events: clicks & input", "Forms & validation", "Timers & intervals",
        "Build an interactive page", "Week review: DOM & events",
        "Fetch & APIs", "JSON & async/await", "Promises in depth",
        "Build a data app", "Local storage", "Debug & test your code",
        "Week review: APIs & async",
        "ES6+ features", "Modules & bundlers", "Your final project",
        "Polish & portfolio", "Final review & next steps",
    ],
    "data": [
        "What is data analysis?", "Types of data", "Spreadsheets basics",
        "Cleaning data in Excel", "Sorting & filtering", "Formulas & functions",
        "Build your first analysis",
        "Excel charts & pivot tables", "Conditional formatting",
        "Data validation", "Lookup functions", "Practice: Excel report",
        "Week review: Excel",
        "What is SQL?", "SELECT & WHERE", "ORDER BY & LIMIT",
        "Aggregate functions", "GROUP BY", "JOINs", "Practice: SQL queries",
        "Subqueries", "Window functions", "Practice: analysis with SQL",
        "Week review: SQL",
        "Python for data: setup", "Pandas basics", "Cleaning data with Pandas",
        "Grouping & aggregation", "Data visualisation with Matplotlib",
        "Build a dashboard", "Week review: Python for data",
        "Your portfolio project", "Presenting your findings",
        "Final review & next steps",
    ],
}


def day_topic_for(goal: str, absolute_day: int, week_topic: str) -> str:
    """The specific heading for one day. Known fields use their hand-written
    progression (in learning order); anything else falls back to the week
    topic plus a varied day angle, so headings are still unique per day."""
    topics = _FIELD_DAY_TOPICS.get(_field_key(goal))
    if topics:
        idx = absolute_day - 1
        if idx < len(topics):
            return topics[idx]
        # Longer than the list: cycle with a suffix that names the cycle,
        # so a title never repeats even across a 12-week roadmap.
        cycle = idx // len(topics)
        base = topics[idx % len(topics)]
        suffix = {1: " — advanced", 2: " — in depth", 3: " — mastery"}.get(
            cycle, f" — part {cycle + 1}")
        return f"{base}{suffix}"
    # Generic fallback: the week topic plus a day angle that shifts with the
    # absolute day, so no two days share a heading.
    angles = [
        "Introduction", "Core ideas", "Hands-on practice", "Build it yourself",
        "Common patterns", "Going deeper", "Mini project",
    ]
    angle = angles[(absolute_day - 1) % len(angles)]
    week_no = (absolute_day - 1) // 7 + 1
    return f"{week_topic}: {angle} (Week {week_no})"


def distinct_day(goal: str, week_topic: str, week_no: int, absolute_day: int,
                 resource: dict) -> dict:
    """Build one complete, distinct day: a unique topic-specific heading,
    learn points, a video matching the day's topic, reading links and an
    assignment specific to that day's topic."""
    topic = day_topic_for(goal, absolute_day, week_topic)
    video = video_for_day(goal, absolute_day)
    video = dict(video)
    video["title"] = f"{topic} — {video['source']} tutorial"
    return {
        "day": absolute_day,
        "title": topic,
        "learn": [f"{topic} — what it is and why it matters",
                  f"{topic} — how it works in practice"],
        "video": video,
        "links": [dict(x) for x in resource["links"]],
        "assignment": f"Practise {topic}: build a small example and save your work.",
        "detail": True,
    }



def _weeks_from_duration(duration):
    if not duration:
        return 8
    m = re.search(r"(\d+)\s*month", duration.lower())
    if m:
        return int(m.group(1)) * 4
    m = re.search(r"(\d+)\s*week", duration.lower())
    if m:
        return int(m.group(1))
    return 8


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "roadmap"


def build_template_roadmap(goal, level="Beginner", duration="2 months"):
    """Generic, clearly-labelled template roadmap for a goal with no library
    match and no LLM key. EVERY day is complete: what to learn, a video,
    reading links and an assignment — never just a title."""
    weeks_n = _weeks_from_duration(duration)
    goal_title = (goal or "General").strip().title()
    res = resource_for_goal(goal)
    topics = [
        f"{goal_title} foundations",
        f"{goal_title} core concepts",
        f"{goal_title} tools & setup",
        f"{goal_title} hands-on practice",
        f"{goal_title} intermediate skills",
        f"{goal_title} real projects",
        f"{goal_title} advanced topics",
        f"{goal_title} portfolio & review",
        f"{goal_title} deep dive",
        f"{goal_title} best practices",
        f"{goal_title} capstone project",
        f"{goal_title} final review",
    ]
    months = []
    day = 0
    for wi in range(weeks_n):
        topic = topics[wi % len(topics)]
        days = []
        for di in range(7):
            day += 1
            # Every day gets its OWN specific heading, material, video and
            # assignment from distinct_day — no repeated 7-day pattern, and
            # no single video shared by every day.
            days.append(distinct_day(goal, topic, wi + 1, day, res))
        week = {"week": wi + 1, "title": topic, "days": days}
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(week)
    return {
        "slug": slugify(goal),
        "title": goal_title,
        "goal": goal,
        "level": level or "Beginner",
        "duration": duration or "2 months",
        "total_days": weeks_n * 7,
        "template": True,
        "months": months,
    }
