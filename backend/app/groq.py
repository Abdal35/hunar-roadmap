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
    day_patterns = [
        ("Introduction to {t}", ["What {t} is and why it matters", "Key terms and overview"],
         "Read the introduction and write a short summary in your own words."),
        ("{t} — core concepts", ["Main ideas", "How the pieces fit together"],
         "Practise the core concepts with a small exercise."),
        ("{t} — hands-on practice", ["Worked examples", "Try it yourself"],
         "Complete the practice exercises for today."),
        ("Build with {t}", ["Apply what you learned", "Build a small example"],
         "Build a small example using today's topic."),
        ("{t} — common patterns", ["Patterns to recognise", "Mistakes to avoid"],
         "Review the patterns and note the common mistakes."),
        ("Mini project: {t}", ["Plan a small project", "Build it step by step"],
         "Build a mini project on today's topic and save it."),
        ("Review & recap: {t}", ["What you learned this week", "What is still unclear"],
         "Write a short recap of the week and list questions to revisit."),
    ]
    months = []
    day = 0
    for wi in range(weeks_n):
        topic = topics[wi % len(topics)]
        days = []
        for di in range(7):
            day += 1
            title_tpl, learn, assignment = day_patterns[di]
            title = title_tpl.format(t=topic)
            days.append({
                "day": day,
                "title": title,
                "learn": [l.format(t=topic) for l in learn],
                "video": dict(res["video"]),
                "links": [dict(x) for x in res["links"]],
                "assignment": assignment,
                "detail": True,
            })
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
