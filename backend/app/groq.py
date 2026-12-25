"""Template roadmap builder + shared helpers.

Live LLM calls live in llm.py (unified routing over Groq, Gemini, Claude
and custom OpenAI-compatible models). This module only builds the honest,
clearly-labelled template roadmap used when no provider is available.
"""
import re


# Real public resources only. Anything we are not sure about gets url=None.
TRUSTED_LINKS = {
    "mdn": {"label": "MDN Web Docs", "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element"},
    "w3schools": {"label": "W3Schools", "url": "https://www.w3schools.com/html/html_intro.asp"},
    "freecodecamp": {"label": "freeCodeCamp", "url": "https://www.freecodecamp.org/learn/responsive-web-design/"},
    "traversy": {"label": "Traversy Media (YouTube)",
                 "url": "https://www.youtube.com/watch?v=UB1O30fR-EE"},
}

# One real, well-known video course + two reading links per field.
# Every video is one specific YouTube video (watch?v=, never a channel
# page) and every link is a specific deep doc/tutorial page (never a
# homepage or section index), all verified. Used by the template
# roadmap, the LLM normaliser and the seed library so EVERY day has a
# video, links and an assignment.
_GOAL_RESOURCES = [
    (("web", "html", "css", "frontend", "full stack", "full-stack"),
     {"video": {"title": 'HTML Crash Course For Absolute Beginners', "source": 'Traversy Media',
                "duration": '~1 hr', "url": 'https://www.youtube.com/watch?v=UB1O30fR-EE'},
      "links": [{"label": "MDN — HTML elements reference",
                 "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element"},
                {"label": "W3Schools — HTML Tutorial",
                 "url": "https://www.w3schools.com/html/html_intro.asp"}]}),
    (("python", "django", "flask", "fastapi"),
     {"video": {"title": 'Python Tutorial - Python Full Course for Beginners', "source": 'Programming with Mosh',
                "duration": '~6 hrs', "url": 'https://www.youtube.com/watch?v=_uQrJ0TkZlc'},
      "links": [{"label": "Python — official tutorial",
                 "url": "https://docs.python.org/3/tutorial/introduction.html"},
                {"label": "freeCodeCamp — Python",
                 "url": "https://www.freecodecamp.org/learn/scientific-computing-with-python/"}]}),
    (("javascript", "node", "react", "next.js", "typescript"),
     {"video": {"title": 'JavaScript Crash Course For Beginners', "source": 'Traversy Media',
                "duration": '~1.5 hrs', "url": 'https://www.youtube.com/watch?v=hdI2bqOjy3c'},
      "links": [{"label": "MDN — JavaScript guide",
                 "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Introduction"},
                {"label": "W3Schools — JavaScript Tutorial",
                 "url": "https://www.w3schools.com/js/js_intro.asp"}]}),
    (("data", "sql", "excel", "statistics"),
     {"video": {"title": 'SQL Tutorial - Full Database Course for Beginners', "source": 'freeCodeCamp.org',
                "duration": '~4 hrs', "url": 'https://www.youtube.com/watch?v=HXV3zeQKqGY'},
      "links": [{"label": "W3Schools — SQL Tutorial",
                 "url": "https://www.w3schools.com/sql/sql_intro.asp"},
                {"label": "freeCodeCamp — Data Analysis",
                 "url": "https://www.freecodecamp.org/learn/data-analysis-with-python/"}]}),
    (("machine learning", "ai engineer", "deep learning", "artificial intelligence"),
     {"video": {"title": 'TensorFlow 2.0 Complete Course - Python Neural Networks for Beginners', "source": 'freeCodeCamp.org',
                "duration": '~7 hrs', "url": 'https://www.youtube.com/watch?v=tPYj3fFJGjk'},
      "links": [{"label": "scikit-learn — user guide",
                 "url": "https://scikit-learn.org/stable/modules/linear_model.html"},
                {"label": "freeCodeCamp — Machine Learning",
                 "url": "https://www.freecodecamp.org/learn/machine-learning-with-python/"}]}),
    (("java", "kotlin", "android", "c++", "cpp"),
     {"video": {"title": 'Java Full Course for Beginners', "source": 'Programming with Mosh',
                "duration": '~2.5 hrs', "url": 'https://www.youtube.com/watch?v=eIrMbAQSU34'},
      "links": [{"label": "Java — official documentation",
                 "url": "https://docs.oracle.com/javase/tutorial/java/javaOO/classes.html"},
                {"label": "W3Schools — Java Tutorial",
                 "url": "https://www.w3schools.com/java/java_intro.asp"}]}),
    (("devops", "aws", "cloud", "docker", "kubernetes"),
     {"video": {"title": 'Docker Containers and Kubernetes Fundamentals – Full Hands-On Course', "source": 'freeCodeCamp.org',
                "duration": '~3 hrs', "url": 'https://www.youtube.com/watch?v=kTp5xUtcalw'},
      "links": [{"label": "AWS — documentation",
                 "url": "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html"},
                {"label": "Docker — getting started",
                 "url": "https://docs.docker.com/engine/containers/run/"}]}),
    (("cyber", "security", "hacking", "ethical"),
     {"video": {"title": 'Full Ethical Hacking Course - Network Penetration Testing for Beginners', "source": 'freeCodeCamp.org',
                "duration": '~15 hrs', "url": 'https://www.youtube.com/watch?v=3Kq1MIfTWCE'},
      "links": [{"label": "OWASP — Top Ten",
                 "url": "https://owasp.org/www-project-top-ten/"},
                {"label": "freeCodeCamp — Information Security",
                 "url": "https://www.freecodecamp.org/learn/information-security/"}]}),
    (("flutter", "mobile", "react native", "ios", "swift"),
     {"video": {"title": 'Flutter Course for Beginners – 37-hour Cross Platform App Development Tutorial', "source": 'freeCodeCamp.org',
                "duration": '~37 hrs', "url": 'https://www.youtube.com/watch?v=VPvVD8t02U8'},
      "links": [{"label": "Flutter — documentation",
                 "url": "https://docs.flutter.dev/get-started/install"},
                {"label": "React Native — documentation",
                 "url": "https://reactnative.dev/docs/getting-started"}]}),
    (("design", "ui/ux", "ux", "figma", "graphic"),
     {"video": {"title": 'UI / UX Design Tutorial – Wireframe, Mockup & Design in Figma', "source": 'freeCodeCamp.org',
                "duration": '~10 hrs', "url": 'https://www.youtube.com/watch?v=c9Wg6Cb_YlU'},
      "links": [{"label": "Figma — learn design",
                 "url": "https://www.figma.com/resources/learn-design/"},
                {"label": "Google — Material Design",
                 "url": "https://m3.material.io/components/buttons/overview"}]}),
    (("marketing", "seo", "content", "writing", "e-commerce", "ecommerce",
      "wordpress", "shopify"),
     {"video": {"title": 'Digital Marketing Course Part - 1 | Digital Marketing Tutorial For Beginners', "source": 'Simplilearn',
                "duration": '~11 hrs', "url": 'https://www.youtube.com/watch?v=nU-IIXBWlS4'},
      "links": [{"label": "Google — Search Essentials",
                 "url": "https://developers.google.com/search/docs/fundamentals/seo-starter-guide"},
                {"label": "Moz — What is SEO",
                 "url": "https://moz.com/learn/seo/what-is-seo"}]}),
    (("blockchain", "crypto", "solidity", "web3"),
     {"video": {"title": 'Solidity, Blockchain, and Smart Contract Course – Beginner to Expert Python Tutorial', "source": 'freeCodeCamp.org',
                "duration": '~16 hrs', "url": 'https://www.youtube.com/watch?v=M576WGiDBdQ'},
      "links": [{"label": "Ethereum — documentation",
                 "url": "https://ethereum.org/en/developers/docs/intro-to-ethereum/"},
                {"label": "Solidity — documentation",
                 "url": "https://docs.soliditylang.org/en/latest/introduction-to-smart-contracts.html"}]}),
    (("game", "unity", "unreal"),
     {"video": {"title": "Learn Unity - Beginner's Game Development Tutorial", "source": 'freeCodeCamp.org',
                "duration": '~4 hrs', "url": 'https://www.youtube.com/watch?v=gB1F9G0JXOo'},
      "links": [{"label": "Unity — documentation",
                 "url": "https://docs.unity3d.com/Manual/Unity2D.html"},
                {"label": "Unity Learn",
                 "url": "https://docs.unity3d.com/Manual/AssetWorkflow.html"}]}),
    (("video", "editing", "capcut", "premiere"),
     {"video": {"title": 'DaVinci Resolve Course - Video Editing for Beginners', "source": 'freeCodeCamp.org',
                "duration": '~4 hrs', "url": 'https://www.youtube.com/watch?v=mgCqndlTWFU'},
      "links": [{"label": "DaVinci Resolve — how to",
                 "url": "https://www.blackmagicdesign.com/products/davinciresolve/how-to"},
                {"label": "DaVinci Resolve — training",
                 "url": "https://www.blackmagicdesign.com/products/davinciresolve/training"}]}),
    (("product", "management"),
     {"video": {"title": 'The Business of Building Apps - App Product Management Course for Developers', "source": 'freeCodeCamp.org',
                "duration": '~8 hrs', "url": 'https://www.youtube.com/watch?v=poLzjLt2yqU'},
      "links": [{"label": "Atlassian — Agile guide",
                 "url": "https://www.atlassian.com/agile"},
                {"label": "roadmap.sh — Product Manager",
                 "url": "https://roadmap.sh/product-manager"}]}),
]

def _keyword_hit(text: str, keywords) -> bool:
    """Whole-word/phrase keyword match. Plain substring matching put
    wrong-field links on roadmaps: "scientist" matched the data pool
    (Chemistry Scientist got SQL links) and "js" matched inside words."""
    g = (text or "").lower()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k.strip()) +
                         r"(?![a-z0-9])", g) for k in keywords)


def resource_for_goal(goal: str) -> dict:
    """The real video + reading links for a goal (by keyword). A goal
    in no known field (Physician, Chef, ...) gets NO pool resource —
    it used to get a Python video and web-design links, which is worse
    than none: live search (Tavily) fills real topic links when a key
    is configured, and fewer related links beat wrong ones. Returns
    fresh copies so callers can safely mutate them."""
    import copy
    if _keyword_hit(goal, ("react native", "flutter")):
        for keywords, res in _GOAL_RESOURCES:
            if "flutter" in keywords:
                return copy.deepcopy(res)
    for keywords, res in _GOAL_RESOURCES:
        if _keyword_hit(goal, keywords):
            return copy.deepcopy(res)
    return {"video": None, "links": []}


# ---- distinct per-day content ----------------------------------------------
# Every day of a roadmap must have its OWN heading, material, video and
# assignment — never the same pattern repeated. The pools below are real,
# specific, well-known free tutorial videos (YouTube watch URLs only, one
# specific video per URL — never a channel page — each verified against a
# source naming the video: the watch page title or the YouTube oEmbed API).
# A day's video is picked by absolute day number, so no two days in the
# same week share a video. Pool sizes: web 84, python 56, javascript 56,
# data 84, default 84 — so a video only repeats after the whole pool is
# used (day 57 for a 56-pool, day 85 for an 84-pool). A 2-month (56-day)
# roadmap therefore has zero repeated videos in every field, and a
# 3-month (84-day) roadmap has zero repeated videos in web/data/default.

_FIELD_VIDEO_POOLS = {
    "web": [
        {'title': 'HTML Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=UB1O30fR-EE'},
        {'title': 'HTML Full Course - Build a Website Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pQN-pnXPaVg'},
        {'title': 'Learn HTML - Full Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=kUMe1FH4CHE'},
        {'title': 'HTML & CSS Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=HGTJBPNC-Gw'},
        {'title': 'HTML & CSS Full Course - Beginner to Pro', 'source': 'SuperSimpleDev', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=G3e-cpL7ofc'},
        {'title': 'Learn HTML & CSS - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=a_iQb1lnAEQ'},
        {'title': 'HTML Crash Course', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=qz0aGYrrlhU'},
        {'title': 'Learn HTML5 and CSS3 From Scratch - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=mU6anWqZJcc'},
        {'title': 'CSS Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=yfoY53QXEnI'},
        {'title': 'CSS Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=1Rs2ND1ryYc'},
        {'title': 'CSS Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=OXGznpKZ_sA'},
        {'title': 'CSS Crash Course Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~25 min', 'url': 'https://www.youtube.com/watch?v=r1xBCi5SOjw'},
        {'title': 'Flexbox CSS In 20 Minutes', 'source': 'Traversy Media', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=JJSoEo8JSnc'},
        {'title': 'CSS Grid Layout Crash Course', 'source': 'Traversy Media', 'duration': '~40 min', 'url': 'https://www.youtube.com/watch?v=jV8B24rSN5o'},
        {'title': 'Build A Responsive Grid CSS Website', 'source': 'Traversy Media', 'duration': '~50 min', 'url': 'https://www.youtube.com/watch?v=moBhzSC455o'},
        {'title': 'Responsive Web Design', 'source': 'Kevin Powell', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=srvUrASNj0s'},
        {'title': 'A practical guide to responsive web design', 'source': 'Kevin Powell', 'duration': '~25 min', 'url': 'https://www.youtube.com/watch?v=x4u1yp3Msao'},
        {'title': 'Getting Started with Grid', 'source': 'Kevin Powell', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=rg7Fvvl3taU'},
        {'title': 'JavaScript Crash Course For Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=hdI2bqOjy3c'},
        {'title': 'JavaScript Programming - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=jS4aFq5-91M'},
        {'title': 'Learn JavaScript - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=PkZNo7MFNFg'},
        {'title': 'React JS Crash Course (2019)', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=sBws8MSXN7A'},
        {'title': 'React JS Crash Course 2021', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=w7ejDZ8SWv8'},
        {'title': 'React JS Tutorial for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=Ke90Tje7VS0'},
        {'title': 'Node.js Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=fBNz5xF-Kx4'},
        {'title': 'Git & GitHub Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=SWYqp7iY_Tc'},
        {'title': 'Tailwind CSS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=dFgzHOX84xQ'},
        {'title': 'Async JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=PoRJizFvM7s'},
        {'title': 'Fetch API Introduction', 'source': 'Traversy Media', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=Oive66jrwBs'},
        {'title': 'JavaScript DOM Crash Course - Part 1', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=0ik6X4DJKCc'},
        {'title': 'JSON Crash Course', 'source': 'Traversy Media', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=wI1CWzNtE-M'},
        {'title': 'AJAX Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=82hnvUYY6QA'},
        {'title': 'JavaScript Course for Beginners – Your First Step to Web Development', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=W6NZfCO5SIk'},
        {'title': 'HTML Tutorial in Hindi', 'source': 'CodeWithHarry', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=BsDoLVMnmZs'},
        {'title': 'HTML Tutorial — How to Make a Super Simple Website', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=PlxWf493en4'},
        {'title': 'HTML and CSS Tutorial for 2021 - COMPLETE Crash Course!', 'source': 'DesignCourse', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=D-h8L5hgW-w'},
        {'title': 'HTML in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=ok-plXXHlWw'},
        {'title': 'CSS in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=OEV8gMkCHXQ'},
        {'title': '100+ JavaScript Concepts You Need to Know', 'source': 'Fireship', 'duration': '~12 min', 'url': 'https://www.youtube.com/watch?v=lkIFF4maKMU'},
        {'title': 'JavaScript Full Course for free', 'source': 'Bro Code', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=8dWL3wF_OMw'},
        {'title': 'Vue JS Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=qZXt1Aom3Cs'},
        {'title': 'Angular Crash Course 2019', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=Fdf5aTYRW0E'},
        {'title': 'Angular for Beginners Course [Full Front End Tutorial with TypeScript]', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=3qBXWUpoPHo'},
        {'title': 'Sass Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=nu5mdN2JIwM'},
        {'title': 'Express JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=L72fhGm1tfE'},
        {'title': 'Bootstrap 5 Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=4sosXZsdy-s'},
        {'title': 'Learn React In 30 Minutes', 'source': 'Web Dev Simplified', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=hQAHSlTtcmY'},
        {'title': 'React in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=Tn6-PIqc4UM'},
        {'title': 'React Hooks Tutorial - 1 - Introduction', 'source': 'Codevolution', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=cF2lQ_gZeA8'},
        {'title': "React Course - Beginner's Tutorial for React JavaScript Library [2022]", 'source': 'freeCodeCamp.org', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=bMknfKXIFA8'},
        {'title': 'Node.js and Express.js Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=Oe421EPjeBE'},
        {'title': 'Node.js Crash Course #1', 'source': 'The Net Ninja', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=zb3Qk8SG5Ms'},
        {'title': 'Git Tutorial for Beginners: Learn Git in 1 Hour', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=8JJ101D3knE'},
        {'title': 'Git and GitHub for Beginners - Crash Course', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=RGOj5yH7evk'},
        {'title': 'Laravel From Scratch', 'source': 'Traversy Media', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=MYyJ4PuL4pY'},
        {'title': 'MongoDB Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=ofme2o29ngU'},
        {'title': 'Mongoose Crash Course - Beginner Through Advanced', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=DZBGEVgL2eE'},
        {'title': 'Learn MongoDB in 1 hour', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=c2M-rlkkT5o'},
        {'title': 'Learn PostgreSQL Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=qw--VYLpxG4'},
        {'title': 'TypeScript Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=BwuLxPH8IDs'},
        {'title': 'Next js Tutorial for Beginners | Nextjs 13 (App Router) with TypeScript', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=ZVnjOPwW4ZA'},
        {'title': 'PHP Programming Language Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=OK_JCtrrv-c'},
        {'title': 'Docker Tutorial', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=3c-iBn73dDE'},
        {'title': 'Docker Crash Course for Absolute Beginners [NEW]', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pg19Z8LL06w'},
        {'title': 'Docker Containers and Kubernetes Fundamentals – Full Hands-On Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=kTp5xUtcalw'},
        {'title': 'Docker and Kubernetes - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=Wf2eSG3owoA'},
        {'title': 'Python Django Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=F5mRW0jo-U4'},
        {'title': 'Flask Course - Python Web Development', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=Z1RJmh_OqeA'},
        {'title': 'HTML & CSS Crash Course Tutorial #1 - Introduction', 'source': 'The Net Ninja', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=hu-q2zYwEYs'},
        {'title': 'SQL for Data Analytics - Learn SQL in 4 Hours', 'source': 'Luke Barousse', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=7mz73uXD9DA'},
        {'title': 'AWS Certified Cloud Practitioner Training', 'source': 'freeCodeCamp.org', 'duration': '~13 hrs', 'url': 'https://www.youtube.com/watch?v=3hLmDS179YE'},
        {'title': 'Computer Networking Course - Network Engineering', 'source': 'freeCodeCamp.org', 'duration': '~9 hrs', 'url': 'https://www.youtube.com/watch?v=qiQR5rTSshw'},
        {'title': 'Go Programming Course', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=YS4e4q9oBaU'},
        {'title': 'Java Full Course for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=eIrMbAQSU34'},
        {'title': 'Full Ethical Hacking Course - Network Penetration Testing for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~15 hrs', 'url': 'https://www.youtube.com/watch?v=3Kq1MIfTWCE'},
        {'title': 'UI / UX Design Tutorial – Wireframe, Mockup & Design in Figma', 'source': 'freeCodeCamp.org', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=c9Wg6Cb_YlU'},
        {'title': 'Solidity, Blockchain, and Smart Contract Course – Beginner to Expert Python Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~16 hrs', 'url': 'https://www.youtube.com/watch?v=M576WGiDBdQ'},
        {'title': 'Kotlin Course - Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=F9UC9DY-vIU'},
        {'title': 'SwiftUI Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=F2ojC6TNwws'},
        {'title': 'Swift Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=comQ1-x2a1Q'},
        {'title': 'Flutter Course for Beginners – 37-hour Cross Platform App Development Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~37 hrs', 'url': 'https://www.youtube.com/watch?v=VPvVD8t02U8'},
        {'title': 'Flutter Essentials - Learn to make apps for Android, iOS, Windows, Mac, Linux (Full Course)', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=P2IGQT3BZQo'},
        {'title': 'React Native Course – Android and iOS App Development', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=obH0Po_RdWk'},
        {'title': 'React Native Full Stack Course – Clerk, Postgres, NativeWind', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=4GtVeULrNks'},
    ],
    "python": [
        {'title': 'Python Tutorial - Python Full Course for Beginners', 'source': 'Programming with Mosh', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=_uQrJ0TkZlc'},
        {'title': 'Learn Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4.5 hrs', 'url': 'https://www.youtube.com/watch?v=rfscVS0vtbw'},
        {'title': 'Python for Beginners - Learn Python in 1 Hour', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=kqtD5dpn9C8'},
        {'title': 'Learn Python Programming - Python Course', 'source': 'Programming with Mosh', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=f79MRyMsjrQ'},
        {'title': 'Python Automation Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=s8XjEuplx_U'},
        {'title': 'Automate with Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=PXMJ6FS7llk'},
        {'title': 'Python Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=8124kv-632k'},
        {'title': 'Python Programming for Beginners - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~4.5 hrs', 'url': 'https://www.youtube.com/watch?v=eWRfhZUzrAc'},
        {'title': 'Python Tutorial for Beginners - Learn Python in 5 Hours', 'source': 'TechWorld with Nana', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=t8pPdKYpowI'},
        {'title': 'Python Full Course', 'source': 'Amigoscode', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=LzYNWme1W6Q'},
        {'title': 'Learn Python by Building Five Games', 'source': 'freeCodeCamp.org', 'duration': '~6.5 hrs', 'url': 'https://www.youtube.com/watch?v=XGf2GcyHPhc'},
        {'title': 'Python Machine Learning Tutorial', 'source': 'Programming with Mosh', 'duration': '~50 min', 'url': 'https://www.youtube.com/watch?v=7eh4d6sabA0'},
        {'title': 'What is Python?', 'source': 'Cloud Academy', 'duration': '~10 min', 'url': 'https://www.youtube.com/watch?v=W2_qqLiIulY'},
        {'title': 'Python OOP Tutorial 1: Classes and Instances', 'source': 'Corey Schafer', 'duration': '~40 min', 'url': 'https://www.youtube.com/watch?v=ZDa-Z5JzLYM'},
        {'title': 'Python OOP Tutorial 2: Class Variables', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=BJ-VvGyQxho'},
        {'title': 'Python OOP Tutorial 3: classmethods and staticmethods', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=rq8cL2XMM5M'},
        {'title': 'Python OOP Tutorial 4: Inheritance', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=RSl87lqOXDE'},
        {'title': 'Python OOP Tutorial 5: Special (Magic/Dunder) Methods', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=3ohzBxoFHAY'},
        {'title': 'Python OOP Tutorial 6: Property Decorators', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=jCzT9XFZ5bw'},
        {'title': 'Python Django Tutorial: Full-Featured Web App Part 1', 'source': 'Corey Schafer', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=UmljXZIypDc'},
        {'title': 'Python Django Tutorial Part 2: Applications and Routes', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=a48xeeo5Vnk'},
        {'title': 'Python Django Tutorial Part 3: Templates', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=qDwdMDQ8oX4'},
        {'title': 'Python Django Tutorial Part 4: Admin Page', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=1PkNiYlkkjo'},
        {'title': 'Python Django Tutorial Part 5: Database and Migrations', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=aHC3uTkT9r8'},
        {'title': 'Python Flask Tutorial: Full-Featured Web App Part 1', 'source': 'Corey Schafer', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=MwZwr5Tvyxo'},
        {'title': 'Data Analysis with Python', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=r-uOLxNrNk8'},
        {'title': 'Data Analysis with Python Course - Numpy, Pandas, Data Visualization', 'source': 'freeCodeCamp.org', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=GPVsHOlRBBI'},
        {'title': 'Data Analysis with Python for Excel Users - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=WcDaZ67TVRo'},
        {'title': 'Python Tutorial for Beginners in Hindi', 'source': 'edureka', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=gfDE2a7MKjA'},
        {'title': 'Intro to Programming & Python', 'source': 'CodeWithHarry', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=7wnove7K-ZQ'},
        {'title': 'Python Tutorial for Absolute Beginners #1', 'source': 'CS Dojo', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=Z1Yd7upQsXY'},
        {'title': 'Python Programming Tutorial 1', 'source': 'sentdex', 'duration': '~15 min', 'url': 'https://www.youtube.com/watch?v=HBxCHonP6Ro'},
        {'title': 'Python Programming', 'source': 'Derek Banas', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=N4mEzFDjqtA'},
        {'title': '#0 Python for Beginners | Programming Tutorial', 'source': 'Telusko', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=QXeEoD0pB3E'},
        {'title': 'Python Full Course for free', 'source': 'Bro Code', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=XKHEtdqhLK8'},
        {'title': 'Python for Everybody - Full University Python Course', 'source': 'freeCodeCamp.org', 'duration': '~14 hrs', 'url': 'https://www.youtube.com/watch?v=8DvywoWv6fI'},
        {'title': 'Python for Beginners | Full Course', 'source': 'Telusko', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=YfO28Ihehbk'},
        {'title': 'Data Structures and Algorithms in Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=pkYVOmU3MgA'},
        {'title': 'Data Structures Easy to Advanced Course - Full Tutorial from a Google Engineer', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=RBSGKlAvoiM'},
        {'title': 'Algorithms and Data Structures Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=8hly31xKli0'},
        {'title': 'Python Django Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=F5mRW0jo-U4'},
        {'title': 'Flask Course - Python Web Development', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=Z1RJmh_OqeA'},
        {'title': 'Python Tutorial: Generators - How to use them and the benefits you receive', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=bD05uGo_sVI'},
        {'title': 'Python Tutorial: virtualenv and why you should use virtual environments', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=N5vscPTWKOk'},
        {'title': 'Python in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=x7X9w_GIm1s'},
        {'title': 'Intermediate Python Programming Course', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=HGOBQPFzWKo'},
        {'title': 'TensorFlow 2.0 Complete Course - Python Neural Networks for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=tPYj3fFJGjk'},
        {'title': 'Solidity, Blockchain, and Smart Contract Course – Beginner to Expert Python Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~16 hrs', 'url': 'https://www.youtube.com/watch?v=M576WGiDBdQ'},
        {'title': 'Python Tutorial for Beginners 4: Lists, Tuples, and Sets', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=W8KRzm-HUcc'},
        {'title': 'Python Tutorial: Comprehensions - How they work and why you should be using them', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=3dt4OGnU5sM'},
        {'title': 'Python Selenium Tutorial #1 - Web Scraping, Bots & Testing', 'source': 'Tech With Tim', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=Xjv1sY630Uc'},
        {'title': 'Python Tutorial: Unit Testing Your Code with the unittest Module', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=6tNS--WetLI'},
        {'title': 'Complete Python Pandas Data Science Tutorial! (Reading CSV/Excel files, Sorting, Filtering, Groupby)', 'source': 'Keith Galli', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=vmEHCJofslg'},
        {'title': 'A Gentle Introduction to Machine Learning', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=Gv9_4yMHFhI'},
        {'title': 'Python for Data Science - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=LHBE6Q9XlzI'},
        {'title': 'Probability explained | Independent and dependent events | Probability and Statistics', 'source': 'Khan Academy', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=uzkc-qNVoOk'},
    ],
    "javascript": [
        {'title': 'JavaScript Crash Course For Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=hdI2bqOjy3c'},
        {'title': 'JavaScript Programming - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=jS4aFq5-91M'},
        {'title': 'Learn JavaScript - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=PkZNo7MFNFg'},
        {'title': 'JavaScript Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=Qqx_wzMmFeA'},
        {'title': 'JavaScript Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=o1IaduQICO0'},
        {'title': 'Modern JavaScript Tutorial', 'source': 'The Net Ninja', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=qoSksQ4s_hg'},
        {'title': 'JavaScript Tutorial', 'source': 'Web Dev Simplified', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=iiADhChRriM'},
        {'title': 'JavaScript ES6, ES7, ES8', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=nZ1DMMsyVyI'},
        {'title': 'JavaScript Tutorial', 'source': 'Web Dev Simplified', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=QTcIXok9wNY'},
        {'title': 'JavaScript Tutorial for Beginners', 'source': 'The Net Ninja', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=iWOYAxlnaww'},
        {'title': 'JavaScript Fundamentals', 'source': 'Web Dev Simplified', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=dyiVsjLTFv0'},
        {'title': 'JavaScript Tutorial', 'source': 'The Net Ninja', 'duration': 'Series', 'url': 'https://www.youtube.com/watch?v=Lr37J1ZUeZI'},
        {'title': 'Async JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=PoRJizFvM7s'},
        {'title': 'Fetch API Introduction', 'source': 'Traversy Media', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=Oive66jrwBs'},
        {'title': 'JavaScript DOM Crash Course - Part 1', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=0ik6X4DJKCc'},
        {'title': 'JSON Crash Course', 'source': 'Traversy Media', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=wI1CWzNtE-M'},
        {'title': 'AJAX Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=82hnvUYY6QA'},
        {'title': 'React JS Crash Course (2019)', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=sBws8MSXN7A'},
        {'title': 'React JS Crash Course 2021', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=w7ejDZ8SWv8'},
        {'title': 'React JS Tutorial for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=Ke90Tje7VS0'},
        {'title': 'Node.js Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=fBNz5xF-Kx4'},
        {'title': 'HTML Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=UB1O30fR-EE'},
        {'title': 'CSS Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=yfoY53QXEnI'},
        {'title': 'HTML Full Course - Build a Website Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pQN-pnXPaVg'},
        {'title': 'HTML & CSS Full Course - Beginner to Pro', 'source': 'SuperSimpleDev', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=G3e-cpL7ofc'},
        {'title': 'Learn HTML & CSS - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=a_iQb1lnAEQ'},
        {'title': 'Git & GitHub Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=SWYqp7iY_Tc'},
        {'title': 'Tailwind CSS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=dFgzHOX84xQ'},
        {'title': 'JavaScript Course for Beginners – Your First Step to Web Development', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=W6NZfCO5SIk'},
        {'title': '100+ JavaScript Concepts You Need to Know', 'source': 'Fireship', 'duration': '~12 min', 'url': 'https://www.youtube.com/watch?v=lkIFF4maKMU'},
        {'title': 'JavaScript Full Course for free', 'source': 'Bro Code', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=8dWL3wF_OMw'},
        {'title': 'Vue JS Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=qZXt1Aom3Cs'},
        {'title': 'Angular Crash Course 2019', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=Fdf5aTYRW0E'},
        {'title': 'Angular for Beginners Course [Full Front End Tutorial with TypeScript]', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=3qBXWUpoPHo'},
        {'title': 'Sass Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=nu5mdN2JIwM'},
        {'title': 'Express JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=L72fhGm1tfE'},
        {'title': 'Bootstrap 5 Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=4sosXZsdy-s'},
        {'title': 'Learn React In 30 Minutes', 'source': 'Web Dev Simplified', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=hQAHSlTtcmY'},
        {'title': 'React in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=Tn6-PIqc4UM'},
        {'title': 'React Hooks Tutorial - 1 - Introduction', 'source': 'Codevolution', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=cF2lQ_gZeA8'},
        {'title': "React Course - Beginner's Tutorial for React JavaScript Library [2022]", 'source': 'freeCodeCamp.org', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=bMknfKXIFA8'},
        {'title': 'Node.js and Express.js Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=Oe421EPjeBE'},
        {'title': 'Node.js Crash Course #1', 'source': 'The Net Ninja', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=zb3Qk8SG5Ms'},
        {'title': 'TypeScript Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=BwuLxPH8IDs'},
        {'title': 'Next js Tutorial for Beginners | Nextjs 13 (App Router) with TypeScript', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=ZVnjOPwW4ZA'},
        {'title': 'PHP Programming Language Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=OK_JCtrrv-c'},
        {'title': 'HTML & CSS Crash Course Tutorial #1 - Introduction', 'source': 'The Net Ninja', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=hu-q2zYwEYs'},
        {'title': 'HTML and CSS Tutorial for 2021 - COMPLETE Crash Course!', 'source': 'DesignCourse', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=D-h8L5hgW-w'},
        {'title': 'HTML Tutorial in Hindi', 'source': 'CodeWithHarry', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=BsDoLVMnmZs'},
        {'title': 'HTML Tutorial — How to Make a Super Simple Website', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=PlxWf493en4'},
        {'title': 'HTML in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=ok-plXXHlWw'},
        {'title': 'CSS in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=OEV8gMkCHXQ'},
        {'title': 'Laravel From Scratch', 'source': 'Traversy Media', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=MYyJ4PuL4pY'},
        {'title': 'MongoDB Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=ofme2o29ngU'},
        {'title': 'Mongoose Crash Course - Beginner Through Advanced', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=DZBGEVgL2eE'},
        {'title': 'Learn MongoDB in 1 hour', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=c2M-rlkkT5o'},
    ],
    "data": [
        {'title': 'SQL Tutorial - Full Database Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=HXV3zeQKqGY'},
        {'title': 'MySQL Database - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=ER8oKX5myE0'},
        {'title': 'SQL Tutorial for Beginners', 'source': 'Programming with Mosh', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=7S_tz1z_5bA'},
        {'title': 'Data Analysis with Python', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=r-uOLxNrNk8'},
        {'title': 'Data Analysis with Python for Excel Users - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=WcDaZ67TVRo'},
        {'title': 'Data Analysis with Python Course - Numpy, Pandas, Data Visualization', 'source': 'freeCodeCamp.org', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=GPVsHOlRBBI'},
        {'title': 'Microsoft Excel Tutorial for Beginners - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=Vl0H-qTclOg'},
        {'title': 'Learn Excel Formulas and Functions', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=gvhsKtjAmgc'},
        {'title': 'Learn Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4.5 hrs', 'url': 'https://www.youtube.com/watch?v=rfscVS0vtbw'},
        {'title': 'Python Tutorial - Python Full Course for Beginners', 'source': 'Programming with Mosh', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=_uQrJ0TkZlc'},
        {'title': 'Learn Python by Building Five Games', 'source': 'freeCodeCamp.org', 'duration': '~6.5 hrs', 'url': 'https://www.youtube.com/watch?v=XGf2GcyHPhc'},
        {'title': 'Python Machine Learning Tutorial', 'source': 'Programming with Mosh', 'duration': '~50 min', 'url': 'https://www.youtube.com/watch?v=7eh4d6sabA0'},
        {'title': 'Python for Data Science - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=LHBE6Q9XlzI'},
        {'title': 'Python Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=8124kv-632k'},
        {'title': 'Python Programming for Beginners - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~4.5 hrs', 'url': 'https://www.youtube.com/watch?v=eWRfhZUzrAc'},
        {'title': 'Python Automation Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=s8XjEuplx_U'},
        {'title': 'Automate with Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=PXMJ6FS7llk'},
        {'title': 'Python Tutorial for Beginners - Learn Python in 5 Hours', 'source': 'TechWorld with Nana', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=t8pPdKYpowI'},
        {'title': 'Python Full Course', 'source': 'Amigoscode', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=LzYNWme1W6Q'},
        {'title': 'Python for Beginners - Learn Python in 1 Hour', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=kqtD5dpn9C8'},
        {'title': 'Learn Python Programming - Python Course', 'source': 'Programming with Mosh', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=f79MRyMsjrQ'},
        {'title': 'Python OOP Tutorial 1: Classes and Instances', 'source': 'Corey Schafer', 'duration': '~40 min', 'url': 'https://www.youtube.com/watch?v=ZDa-Z5JzLYM'},
        {'title': 'Python Django Tutorial: Full-Featured Web App Part 1', 'source': 'Corey Schafer', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=UmljXZIypDc'},
        {'title': 'Python Django Tutorial Part 3: Templates', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=qDwdMDQ8oX4'},
        {'title': 'JavaScript Programming - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=jS4aFq5-91M'},
        {'title': 'Learn JavaScript - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=PkZNo7MFNFg'},
        {'title': 'JavaScript Crash Course For Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=hdI2bqOjy3c'},
        {'title': 'HTML Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=UB1O30fR-EE'},
        {'title': 'SQL for Data Analytics - Learn SQL in 4 Hours', 'source': 'Luke Barousse', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=7mz73uXD9DA'},
        {'title': 'Learn PostgreSQL Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=qw--VYLpxG4'},
        {'title': 'Learn MongoDB in 1 hour', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=c2M-rlkkT5o'},
        {'title': 'StatQuest: Random Forests Part 1 - Building, Using and Evaluating', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=J4Wdy0Wc_xQ'},
        {'title': 'The Essential Main Ideas of Neural Networks', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=CqOfi41LfDw'},
        {'title': 'StatQuest: Logistic Regression', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=yIYKR4sgzI8'},
        {'title': 'StatQuest: Principal Component Analysis (PCA), Step-by-Step', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=FgakZw6K1QQ'},
        {'title': 'StatQuest: K-means clustering', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=4b5d3muPQmA'},
        {'title': 'StatQuest: Decision Trees', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=7VeUPuFGJHk'},
        {'title': 'Naive Bayes, Clearly Explained!!!', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=O2L2Uv9pdDA'},
        {'title': 'Machine Learning Fundamentals: Cross Validation', 'source': 'StatQuest', 'duration': '~15 min', 'url': 'https://www.youtube.com/watch?v=fSytzGwwBVw'},
        {'title': 'Machine Learning Fundamentals: Bias and Variance', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=EuBBz3bI-aA'},
        {'title': "The Beginner's Guide to Excel - Excel Basics Tutorial", 'source': 'Leila Gharani', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=rwbho0CgEAE'},
        {'title': 'TensorFlow 2.0 Complete Course - Python Neural Networks for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=tPYj3fFJGjk'},
        {'title': 'AWS Certified Cloud Practitioner Training', 'source': 'freeCodeCamp.org', 'duration': '~13 hrs', 'url': 'https://www.youtube.com/watch?v=3hLmDS179YE'},
        {'title': 'Data Structures and Algorithms in Python - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=pkYVOmU3MgA'},
        {'title': 'Data Structures Easy to Advanced Course - Full Tutorial from a Google Engineer', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=RBSGKlAvoiM'},
        {'title': 'Algorithms and Data Structures Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=8hly31xKli0'},
        {'title': 'Python Tutorial: Generators - How to use them and the benefits you receive', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=bD05uGo_sVI'},
        {'title': 'Python Tutorial: virtualenv and why you should use virtual environments', 'source': 'Corey Schafer', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=N5vscPTWKOk'},
        {'title': 'Python in 100 Seconds', 'source': 'Fireship', 'duration': '~2 min', 'url': 'https://www.youtube.com/watch?v=x7X9w_GIm1s'},
        {'title': '#0 Python for Beginners | Programming Tutorial', 'source': 'Telusko', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=QXeEoD0pB3E'},
        {'title': 'Python Full Course for free', 'source': 'Bro Code', 'duration': '~12 hrs', 'url': 'https://www.youtube.com/watch?v=XKHEtdqhLK8'},
        {'title': 'Python for Everybody - Full University Python Course', 'source': 'freeCodeCamp.org', 'duration': '~14 hrs', 'url': 'https://www.youtube.com/watch?v=8DvywoWv6fI'},
        {'title': 'Python for Beginners | Full Course', 'source': 'Telusko', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=YfO28Ihehbk'},
        {'title': 'Python Tutorial for Beginners in Hindi', 'source': 'edureka', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=gfDE2a7MKjA'},
        {'title': 'Intro to Programming & Python', 'source': 'CodeWithHarry', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=7wnove7K-ZQ'},
        {'title': 'Python Tutorial for Absolute Beginners #1', 'source': 'CS Dojo', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=Z1Yd7upQsXY'},
        {'title': 'Python Programming Tutorial 1', 'source': 'sentdex', 'duration': '~15 min', 'url': 'https://www.youtube.com/watch?v=HBxCHonP6Ro'},
        {'title': 'Python Programming', 'source': 'Derek Banas', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=N4mEzFDjqtA'},
        {'title': 'Python Django Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=F5mRW0jo-U4'},
        {'title': 'Flask Course - Python Web Development', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=Z1RJmh_OqeA'},
        {'title': 'Intermediate Python Programming Course', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=HGOBQPFzWKo'},
        {'title': 'Docker Crash Course for Absolute Beginners [NEW]', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pg19Z8LL06w'},
        {'title': 'Docker Containers and Kubernetes Fundamentals – Full Hands-On Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=kTp5xUtcalw'},
        {'title': 'Docker and Kubernetes - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=Wf2eSG3owoA'},
        {'title': 'Docker Tutorial', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=3c-iBn73dDE'},
        {'title': 'MongoDB Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=ofme2o29ngU'},
        {'title': 'Mongoose Crash Course - Beginner Through Advanced', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=DZBGEVgL2eE'},
        {'title': 'Git Tutorial for Beginners: Learn Git in 1 Hour', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=8JJ101D3knE'},
        {'title': 'Computer Networking Course - Network Engineering', 'source': 'freeCodeCamp.org', 'duration': '~9 hrs', 'url': 'https://www.youtube.com/watch?v=qiQR5rTSshw'},
        {'title': 'A Gentle Introduction to Machine Learning', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=Gv9_4yMHFhI'},
        {'title': 'Complete Python Pandas Data Science Tutorial! (Reading CSV/Excel files, Sorting, Filtering, Groupby)', 'source': 'Keith Galli', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=vmEHCJofslg'},
        {'title': 'Probability explained | Independent and dependent events | Probability and Statistics', 'source': 'Khan Academy', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=uzkc-qNVoOk'},
        {'title': 'Git and GitHub for Beginners - Crash Course', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=RGOj5yH7evk'},
        {'title': 'Java Full Course for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=eIrMbAQSU34'},
        {'title': 'Go Programming Course', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=YS4e4q9oBaU'},
        {'title': 'Full Ethical Hacking Course - Network Penetration Testing for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~15 hrs', 'url': 'https://www.youtube.com/watch?v=3Kq1MIfTWCE'},
        {'title': 'UI / UX Design Tutorial – Wireframe, Mockup & Design in Figma', 'source': 'freeCodeCamp.org', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=c9Wg6Cb_YlU'},
        {'title': 'Learn React In 30 Minutes', 'source': 'Web Dev Simplified', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=hQAHSlTtcmY'},
        {'title': 'Vue JS Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=qZXt1Aom3Cs'},
        {'title': 'Angular Crash Course 2019', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=Fdf5aTYRW0E'},
        {'title': 'HTML & CSS Crash Course Tutorial #1 - Introduction', 'source': 'The Net Ninja', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=hu-q2zYwEYs'},
        {'title': 'Next js Tutorial for Beginners | Nextjs 13 (App Router) with TypeScript', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=ZVnjOPwW4ZA'},
        {'title': 'JavaScript Course for Beginners – Your First Step to Web Development', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=W6NZfCO5SIk'},
        {'title': '100+ JavaScript Concepts You Need to Know', 'source': 'Fireship', 'duration': '~12 min', 'url': 'https://www.youtube.com/watch?v=lkIFF4maKMU'},
    ],
    "default": [
        {'title': 'HTML Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=UB1O30fR-EE'},
        {'title': 'HTML Full Course - Build a Website Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pQN-pnXPaVg'},
        {'title': 'Learn HTML - Full Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=kUMe1FH4CHE'},
        {'title': 'HTML & CSS Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=HGTJBPNC-Gw'},
        {'title': 'HTML & CSS Full Course - Beginner to Pro', 'source': 'SuperSimpleDev', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=G3e-cpL7ofc'},
        {'title': 'Learn HTML & CSS - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=a_iQb1lnAEQ'},
        {'title': 'HTML Crash Course', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=qz0aGYrrlhU'},
        {'title': 'Learn HTML5 and CSS3 From Scratch - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=mU6anWqZJcc'},
        {'title': 'CSS Crash Course For Absolute Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=yfoY53QXEnI'},
        {'title': 'CSS Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=1Rs2ND1ryYc'},
        {'title': 'CSS Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=OXGznpKZ_sA'},
        {'title': 'CSS Crash Course Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~25 min', 'url': 'https://www.youtube.com/watch?v=r1xBCi5SOjw'},
        {'title': 'Flexbox CSS In 20 Minutes', 'source': 'Traversy Media', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=JJSoEo8JSnc'},
        {'title': 'CSS Grid Layout Crash Course', 'source': 'Traversy Media', 'duration': '~40 min', 'url': 'https://www.youtube.com/watch?v=jV8B24rSN5o'},
        {'title': 'Build A Responsive Grid CSS Website', 'source': 'Traversy Media', 'duration': '~50 min', 'url': 'https://www.youtube.com/watch?v=moBhzSC455o'},
        {'title': 'Responsive Web Design', 'source': 'Kevin Powell', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=srvUrASNj0s'},
        {'title': 'A practical guide to responsive web design', 'source': 'Kevin Powell', 'duration': '~25 min', 'url': 'https://www.youtube.com/watch?v=x4u1yp3Msao'},
        {'title': 'Getting Started with Grid', 'source': 'Kevin Powell', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=rg7Fvvl3taU'},
        {'title': 'JavaScript Crash Course For Beginners', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=hdI2bqOjy3c'},
        {'title': 'JavaScript Programming - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=jS4aFq5-91M'},
        {'title': 'Learn JavaScript - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3.5 hrs', 'url': 'https://www.youtube.com/watch?v=PkZNo7MFNFg'},
        {'title': 'React JS Crash Course (2019)', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=sBws8MSXN7A'},
        {'title': 'React JS Crash Course 2021', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=w7ejDZ8SWv8'},
        {'title': 'React JS Tutorial for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=Ke90Tje7VS0'},
        {'title': 'Node.js Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=fBNz5xF-Kx4'},
        {'title': 'Git & GitHub Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=SWYqp7iY_Tc'},
        {'title': 'Tailwind CSS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=dFgzHOX84xQ'},
        {'title': 'Async JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=PoRJizFvM7s'},
        {'title': 'TensorFlow 2.0 Complete Course - Python Neural Networks for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=tPYj3fFJGjk'},
        {'title': 'Solidity, Blockchain, and Smart Contract Course – Beginner to Expert Python Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~16 hrs', 'url': 'https://www.youtube.com/watch?v=M576WGiDBdQ'},
        {'title': 'Full Ethical Hacking Course - Network Penetration Testing for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~15 hrs', 'url': 'https://www.youtube.com/watch?v=3Kq1MIfTWCE'},
        {'title': 'AWS Certified Cloud Practitioner Training', 'source': 'freeCodeCamp.org', 'duration': '~13 hrs', 'url': 'https://www.youtube.com/watch?v=3hLmDS179YE'},
        {'title': 'Docker Containers and Kubernetes Fundamentals – Full Hands-On Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=kTp5xUtcalw'},
        {'title': 'Docker and Kubernetes - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=Wf2eSG3owoA'},
        {'title': 'Docker Crash Course for Absolute Beginners [NEW]', 'source': 'freeCodeCamp.org', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=pg19Z8LL06w'},
        {'title': 'Docker Tutorial', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=3c-iBn73dDE'},
        {'title': 'Flutter Course for Beginners – 37-hour Cross Platform App Development Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~37 hrs', 'url': 'https://www.youtube.com/watch?v=VPvVD8t02U8'},
        {'title': 'Flutter Essentials - Learn to make apps for Android, iOS, Windows, Mac, Linux (Full Course)', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=P2IGQT3BZQo'},
        {'title': 'React Native Course – Android and iOS App Development', 'source': 'freeCodeCamp.org', 'duration': '~6 hrs', 'url': 'https://www.youtube.com/watch?v=obH0Po_RdWk'},
        {'title': 'React Native Full Stack Course – Clerk, Postgres, NativeWind', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=4GtVeULrNks'},
        {'title': 'Flutter Course - Full Tutorial for Beginners (Build iOS and Android Apps)', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=pTJJsmejUOQ'},
        {'title': 'Dart Programming Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=Ej_Pcr4uC2Q'},
        {'title': 'Kotlin Course - Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=F9UC9DY-vIU'},
        {'title': 'SwiftUI Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=F2ojC6TNwws'},
        {'title': 'Swift Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=comQ1-x2a1Q'},
        {'title': "Learn Unity - Beginner's Game Development Tutorial", 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=gB1F9G0JXOo'},
        {'title': 'C++ Tutorial for Beginners', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=ZzaPdXTrSb8'},
        {'title': 'C++ Tutorial for Beginners - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=vLnPwxZdW4Y'},
        {'title': 'C Programming Tutorial for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~22 hrs', 'url': 'https://www.youtube.com/watch?v=KJgsSFOSQv0'},
        {'title': 'Java Full Course for Beginners', 'source': 'Programming with Mosh', 'duration': '~2.5 hrs', 'url': 'https://www.youtube.com/watch?v=eIrMbAQSU34'},
        {'title': 'Rust Programming Tutorial', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=MsocPEZBd-M'},
        {'title': 'Go Programming Course', 'source': 'freeCodeCamp.org', 'duration': '~7 hrs', 'url': 'https://www.youtube.com/watch?v=YS4e4q9oBaU'},
        {'title': 'PHP Programming Language Tutorial - Full Course', 'source': 'freeCodeCamp.org', 'duration': '~5 hrs', 'url': 'https://www.youtube.com/watch?v=OK_JCtrrv-c'},
        {'title': 'Digital Marketing Course Part - 1 | Digital Marketing Tutorial For Beginners', 'source': 'Simplilearn', 'duration': '~11 hrs', 'url': 'https://www.youtube.com/watch?v=nU-IIXBWlS4'},
        {'title': 'UI / UX Design Tutorial – Wireframe, Mockup & Design in Figma', 'source': 'freeCodeCamp.org', 'duration': '~10 hrs', 'url': 'https://www.youtube.com/watch?v=c9Wg6Cb_YlU'},
        {'title': 'DaVinci Resolve Course - Video Editing for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=mgCqndlTWFU'},
        {'title': 'The Business of Building Apps - App Product Management Course for Developers', 'source': 'freeCodeCamp.org', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=poLzjLt2yqU'},
        {'title': 'Computer Networking Course - Network Engineering', 'source': 'freeCodeCamp.org', 'duration': '~9 hrs', 'url': 'https://www.youtube.com/watch?v=qiQR5rTSshw'},
        {'title': 'StatQuest: Random Forests Part 1 - Building, Using and Evaluating', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=J4Wdy0Wc_xQ'},
        {'title': 'The Essential Main Ideas of Neural Networks', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=CqOfi41LfDw'},
        {'title': 'StatQuest: Logistic Regression', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=yIYKR4sgzI8'},
        {'title': 'StatQuest: Principal Component Analysis (PCA), Step-by-Step', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=FgakZw6K1QQ'},
        {'title': 'StatQuest: K-means clustering', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=4b5d3muPQmA'},
        {'title': 'StatQuest: Decision Trees', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=7VeUPuFGJHk'},
        {'title': 'Naive Bayes, Clearly Explained!!!', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=O2L2Uv9pdDA'},
        {'title': 'Machine Learning Fundamentals: Cross Validation', 'source': 'StatQuest', 'duration': '~15 min', 'url': 'https://www.youtube.com/watch?v=fSytzGwwBVw'},
        {'title': 'Machine Learning Fundamentals: Bias and Variance', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=EuBBz3bI-aA'},
        {'title': 'A Gentle Introduction to Machine Learning', 'source': 'StatQuest', 'duration': '~20 min', 'url': 'https://www.youtube.com/watch?v=Gv9_4yMHFhI'},
        {'title': 'SQL for Data Analytics - Learn SQL in 4 Hours', 'source': 'Luke Barousse', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=7mz73uXD9DA'},
        {'title': 'Learn PostgreSQL Tutorial - Full Course for Beginners', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=qw--VYLpxG4'},
        {'title': 'Learn MongoDB in 1 hour', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=c2M-rlkkT5o'},
        {'title': "The Beginner's Guide to Excel - Excel Basics Tutorial", 'source': 'Leila Gharani', 'duration': '~3 hrs', 'url': 'https://www.youtube.com/watch?v=rwbho0CgEAE'},
        {'title': 'Git Tutorial for Beginners: Learn Git in 1 Hour', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=8JJ101D3knE'},
        {'title': 'Git and GitHub for Beginners - Crash Course', 'source': 'freeCodeCamp.org', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=RGOj5yH7evk'},
        {'title': 'JavaScript Course for Beginners – Your First Step to Web Development', 'source': 'Programming with Mosh', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=W6NZfCO5SIk'},
        {'title': '100+ JavaScript Concepts You Need to Know', 'source': 'Fireship', 'duration': '~12 min', 'url': 'https://www.youtube.com/watch?v=lkIFF4maKMU'},
        {'title': 'JavaScript Full Course for free', 'source': 'Bro Code', 'duration': '~8 hrs', 'url': 'https://www.youtube.com/watch?v=8dWL3wF_OMw'},
        {'title': 'Vue JS Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=qZXt1Aom3Cs'},
        {'title': 'Angular Crash Course 2019', 'source': 'Traversy Media', 'duration': '~2 hrs', 'url': 'https://www.youtube.com/watch?v=Fdf5aTYRW0E'},
        {'title': 'Angular for Beginners Course [Full Front End Tutorial with TypeScript]', 'source': 'freeCodeCamp.org', 'duration': '~4 hrs', 'url': 'https://www.youtube.com/watch?v=3qBXWUpoPHo'},
        {'title': 'Sass Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=nu5mdN2JIwM'},
        {'title': 'Express JS Crash Course', 'source': 'Traversy Media', 'duration': '~1 hr', 'url': 'https://www.youtube.com/watch?v=L72fhGm1tfE'},
        {'title': 'Bootstrap 5 Crash Course', 'source': 'Traversy Media', 'duration': '~1.5 hrs', 'url': 'https://www.youtube.com/watch?v=4sosXZsdy-s'},
        {'title': 'Learn React In 30 Minutes', 'source': 'Web Dev Simplified', 'duration': '~30 min', 'url': 'https://www.youtube.com/watch?v=hQAHSlTtcmY'},
    ],
}

# ---- distinct per-day reading links ---------------------------------------
# Real, specific doc/tutorial pages per field (168 for web/data/default,
# 112 for python/javascript — 2 links per day, so a 56-day roadmap needs
# 112 distinct links and an 84-day roadmap needs 168; web is 168 because
# it also serves the 3-month Full Stack roadmap). Every link is a deep
# page for one topic, never a homepage or section index. links_for_day()
# hands out 2 consecutive pool entries per day, so the 2 links on one day
# differ, no two days in a week share a link, and a link only repeats
# after the whole pool has been used (day 57 for a 112-pool, day 85 for
# a 168-pool).
_FIELD_LINK_POOLS = {
    "web": [
        {'label': 'MDN - Heading elements', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/heading_elements'},
        {'label': 'MDN - HTML elements reference', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element'},
        {'label': 'MDN - <a>: the Anchor element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/a'},
        {'label': 'MDN - <img>: the Image Embed element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/img'},
        {'label': 'MDN - <form>: the Form element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/form'},
        {'label': 'MDN - <input>: the Input element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/input'},
        {'label': 'MDN - <table>: the Table element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/table'},
        {'label': 'MDN - <ul>: the Unordered List element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ul'},
        {'label': 'MDN - <button>: the Button element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/button'},
        {'label': 'MDN - <select>: the Select element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/select'},
        {'label': 'MDN - CSS colors', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_colors'},
        {'label': 'MDN - CSS selectors', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_selectors'},
        {'label': 'MDN - CSS box model', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/box_model'},
        {'label': 'MDN - CSS color values', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/color_value'},
        {'label': 'MDN - CSS font', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/font'},
        {'label': 'MDN - CSS flexible box layout', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_flexible_box_layout'},
        {'label': 'MDN - CSS grid layout', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_grid_layout'},
        {'label': 'MDN - Using media queries', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/Media_Queries/Using_media_queries'},
        {'label': 'MDN - Using CSS transitions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_transitions/Using_CSS_transitions'},
        {'label': 'MDN - Using CSS animations', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_animations/Using_CSS_animations'},
        {'label': 'MDN - CSS position', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/position'},
        {'label': 'W3Schools - HTML Introduction', 'url': 'https://www.w3schools.com/html/html_intro.asp'},
        {'label': 'W3Schools - HTML Elements', 'url': 'https://www.w3schools.com/html/html_elements.asp'},
        {'label': 'W3Schools - HTML Headings', 'url': 'https://www.w3schools.com/html/html_headings.asp'},
        {'label': 'W3Schools - HTML Paragraphs', 'url': 'https://www.w3schools.com/html/html_paragraphs.asp'},
        {'label': 'W3Schools - HTML Links', 'url': 'https://www.w3schools.com/html/html_links.asp'},
        {'label': 'W3Schools - HTML Images', 'url': 'https://www.w3schools.com/html/html_images.asp'},
        {'label': 'W3Schools - HTML Lists', 'url': 'https://www.w3schools.com/html/html_lists.asp'},
        {'label': 'W3Schools - HTML Tables', 'url': 'https://www.w3schools.com/html/html_tables.asp'},
        {'label': 'W3Schools - HTML Forms', 'url': 'https://www.w3schools.com/html/html_forms.asp'},
        {'label': 'W3Schools - HTML Input Types', 'url': 'https://www.w3schools.com/html/html_form_input_types.asp'},
        {'label': 'W3Schools - HTML Semantic Elements', 'url': 'https://www.w3schools.com/html/html5_semantic_elements.asp'},
        {'label': 'W3Schools - HTML Media', 'url': 'https://www.w3schools.com/html/html_media.asp'},
        {'label': 'W3Schools - CSS Introduction', 'url': 'https://www.w3schools.com/css/css_intro.asp'},
        {'label': 'W3Schools - CSS Syntax', 'url': 'https://www.w3schools.com/css/css_syntax.asp'},
        {'label': 'W3Schools - CSS Selectors', 'url': 'https://www.w3schools.com/css/css_selectors.asp'},
        {'label': 'W3Schools - CSS Colors', 'url': 'https://www.w3schools.com/css/css_colors.asp'},
        {'label': 'W3Schools - CSS Fonts', 'url': 'https://www.w3schools.com/css/css_font.asp'},
        {'label': 'W3Schools - CSS Box Model', 'url': 'https://www.w3schools.com/css/css_boxmodel.asp'},
        {'label': 'W3Schools - CSS Position', 'url': 'https://www.w3schools.com/css/css_position.asp'},
        {'label': 'W3Schools - CSS Flexbox', 'url': 'https://www.w3schools.com/css/css3_flexbox.asp'},
        {'label': 'W3Schools - CSS Grid', 'url': 'https://www.w3schools.com/css/css_grid.asp'},
        {'label': 'W3Schools - CSS Media Queries', 'url': 'https://www.w3schools.com/css/css3_mediaqueries.asp'},
        {'label': 'W3Schools - CSS Transitions', 'url': 'https://www.w3schools.com/css/css3_transitions.asp'},
        {'label': 'W3Schools - CSS Animations', 'url': 'https://www.w3schools.com/css/css3_animations.asp'},
        {'label': 'React - Render and Commit', 'url': 'https://react.dev/learn/render-and-commit'},
        {'label': 'React - Describing the UI', 'url': 'https://react.dev/learn/describing-the-ui'},
        {'label': 'React - Adding Interactivity', 'url': 'https://react.dev/learn/adding-interactivity'},
        {'label': 'React - Managing State', 'url': 'https://react.dev/learn/managing-state'},
        {'label': 'React - Thinking in React', 'url': 'https://react.dev/learn/thinking-in-react'},
        {'label': 'React - Reference', 'url': 'https://react.dev/reference/react'},
        {'label': 'Git - Getting a Git Repository', 'url': 'https://git-scm.com/book/en/v2/Git-Basics-Getting-a-Git-Repository'},
        {'label': 'Git - Pro Git book', 'url': 'https://git-scm.com/book/en/v2'},
        {'label': 'GitHub - Hello World quickstart', 'url': 'https://docs.github.com/en/get-started/quickstart/hello-world'},
        {'label': 'MDN - HTTP GET method', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods/GET'},
        {'label': 'MDN - Fetch API', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API'},
        {'label': 'MDN - <p>: the Paragraph element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/p'},
        {'label': 'MDN - <span>: the Content Span element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/span'},
        {'label': 'MDN - <div>: the Content Division element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/div'},
        {'label': 'MDN - <section>: the Generic Section element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/section'},
        {'label': 'MDN - <article>: the Article Contents element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/article'},
        {'label': 'MDN - <footer>: the Footer element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/footer'},
        {'label': 'MDN - <main>: the Main element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/main'},
        {'label': 'MDN - <nav>: the Navigation Section element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/nav'},
        {'label': 'MDN - <video>: the Video Embed element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/video'},
        {'label': 'MDN - <iframe>: the Inline Frame element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe'},
        {'label': 'MDN - <canvas>: the Graphics Canvas element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/canvas'},
        {'label': 'MDN - <script>: the Script element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/script'},
        {'label': 'MDN - <link>: the External Resource Link element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/link'},
        {'label': 'MDN - <meta>: the Metadata element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/meta'},
        {'label': 'MDN - <title>: the Document Title element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/title'},
        {'label': 'MDN - CSS background', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/background'},
        {'label': 'MDN - CSS border', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/border'},
        {'label': 'MDN - CSS margin', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/margin'},
        {'label': 'MDN - CSS padding', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/padding'},
        {'label': 'MDN - CSS width', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/width'},
        {'label': 'MDN - CSS height', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/height'},
        {'label': 'MDN - CSS flex', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/flex'},
        {'label': 'MDN - CSS grid', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/grid'},
        {'label': 'MDN - CSS text-align', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/text-align'},
        {'label': 'MDN - CSS overflow', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/overflow'},
        {'label': 'MDN - CSS z-index', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/z-index'},
        {'label': 'MDN - CSS box-shadow', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/box-shadow'},
        {'label': 'MDN - CSS border-radius', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/border-radius'},
        {'label': 'MDN — Abbr', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/abbr'},
        {'label': 'MDN — Address', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/address'},
        {'label': 'MDN — Area', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/area'},
        {'label': 'MDN — Aside', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/aside'},
        {'label': 'MDN — B', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/b'},
        {'label': 'MDN — Base', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/base'},
        {'label': 'MDN — Bdi', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/bdi'},
        {'label': 'MDN — Bdo', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/bdo'},
        {'label': 'MDN — Blockquote', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/blockquote'},
        {'label': 'MDN — Body', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/body'},
        {'label': 'MDN — Br', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/br'},
        {'label': 'MDN — Caption', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/caption'},
        {'label': 'MDN — Cite', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/cite'},
        {'label': 'MDN — Code', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/code'},
        {'label': 'MDN — Col', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/col'},
        {'label': 'MDN — Colgroup', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/colgroup'},
        {'label': 'MDN — Data', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/data'},
        {'label': 'MDN — Datalist', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/datalist'},
        {'label': 'MDN — Dd', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dd'},
        {'label': 'MDN — Del', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/del'},
        {'label': 'MDN — Details', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/details'},
        {'label': 'MDN — Dfn', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dfn'},
        {'label': 'MDN — Dialog', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dialog'},
        {'label': 'MDN — Dl', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dl'},
        {'label': 'MDN — Dt', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dt'},
        {'label': 'MDN — Em', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/em'},
        {'label': 'MDN — Embed', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/embed'},
        {'label': 'MDN — Fieldset', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/fieldset'},
        {'label': 'MDN — Figcaption', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/figcaption'},
        {'label': 'MDN — Figure', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/figure'},
        {'label': 'MDN — H1', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/h1'},
        {'label': 'MDN — Head', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/head'},
        {'label': 'MDN — Header', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/header'},
        {'label': 'MDN — Hgroup', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/hgroup'},
        {'label': 'MDN — Hr', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/hr'},
        {'label': 'MDN — I', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/i'},
        {'label': 'MDN — Ins', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ins'},
        {'label': 'MDN — Kbd', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/kbd'},
        {'label': 'MDN — Legend', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/legend'},
        {'label': 'MDN — Li', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/li'},
        {'label': 'MDN — Map', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/map'},
        {'label': 'MDN — Mark', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/mark'},
        {'label': 'MDN — Menu', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/menu'},
        {'label': 'MDN — Meter', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/meter'},
        {'label': 'MDN — Noscript', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/noscript'},
        {'label': 'MDN — Object', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/object'},
        {'label': 'MDN — Ol', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ol'},
        {'label': 'MDN — Optgroup', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/optgroup'},
        {'label': 'MDN — Option', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/option'},
        {'label': 'MDN — Output', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/output'},
        {'label': 'MDN — Picture', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/picture'},
        {'label': 'MDN — Pre', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/pre'},
        {'label': 'MDN — Progress', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/progress'},
        {'label': 'MDN — Q', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/q'},
        {'label': 'MDN — Rp', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/rp'},
        {'label': 'MDN — Rt', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/rt'},
        {'label': 'MDN — Ruby', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ruby'},
        {'label': 'MDN — S', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/s'},
        {'label': 'MDN — Samp', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/samp'},
        {'label': 'MDN — Search', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/search'},
        {'label': 'MDN — Slot', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/slot'},
        {'label': 'MDN — Small', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/small'},
        {'label': 'MDN — Source', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/source'},
        {'label': 'MDN — Strong', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/strong'},
        {'label': 'MDN — Style', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/style'},
        {'label': 'MDN — Sub', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/sub'},
        {'label': 'MDN — Summary', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/summary'},
        {'label': 'MDN — Sup', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/sup'},
        {'label': 'MDN — Tbody', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/tbody'},
        {'label': 'MDN — Td', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/td'},
        {'label': 'MDN — Template', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/template'},
        {'label': 'MDN — Textarea', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/textarea'},
        {'label': 'MDN — Tfoot', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/tfoot'},
        {'label': 'MDN — Th', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/th'},
        {'label': 'MDN — Thead', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/thead'},
        {'label': 'MDN — Time', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/time'},
        {'label': 'MDN — Track', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/track'},
        {'label': 'MDN — U', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/u'},
        {'label': 'MDN — Var', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/var'},
        {'label': 'MDN — Wbr', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/wbr'},
        {'label': 'MDN — Align Items', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/align-items'},
        {'label': 'MDN — Animation', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/animation'},
        {'label': 'MDN — Background Clip', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/background-clip'},
        {'label': 'MDN — Background Image', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/background-image'},
    ],
    "python": [
        {'label': 'Python Tutorial - Whetting Your Appetite', 'url': 'https://docs.python.org/3/tutorial/appetite.html'},
        {'label': 'Python Tutorial - Using the Interpreter', 'url': 'https://docs.python.org/3/tutorial/interpreter.html'},
        {'label': 'Python Tutorial - An Informal Introduction', 'url': 'https://docs.python.org/3/tutorial/introduction.html'},
        {'label': 'Python Tutorial - Control Flow', 'url': 'https://docs.python.org/3/tutorial/controlflow.html'},
        {'label': 'Python Tutorial - Data Structures', 'url': 'https://docs.python.org/3/tutorial/datastructures.html'},
        {'label': 'Python Tutorial - Modules', 'url': 'https://docs.python.org/3/tutorial/modules.html'},
        {'label': 'Python Tutorial - Input and Output', 'url': 'https://docs.python.org/3/tutorial/inputoutput.html'},
        {'label': 'Python Tutorial - Errors and Exceptions', 'url': 'https://docs.python.org/3/tutorial/errors.html'},
        {'label': 'Python Tutorial - Classes', 'url': 'https://docs.python.org/3/tutorial/classes.html'},
        {'label': 'Python Tutorial - Standard Library', 'url': 'https://docs.python.org/3/tutorial/stdlib.html'},
        {'label': 'Python Tutorial - Standard Library II', 'url': 'https://docs.python.org/3/tutorial/stdlib2.html'},
        {'label': 'Python Tutorial - Virtual Environments', 'url': 'https://docs.python.org/3/tutorial/venv.html'},
        {'label': 'Python Tutorial - Floating Point Arithmetic', 'url': 'https://docs.python.org/3/tutorial/floatingpoint.html'},
        {'label': 'Python Library - Built-in Functions', 'url': 'https://docs.python.org/3/library/functions.html'},
        {'label': 'Python Library - Built-in Types', 'url': 'https://docs.python.org/3/library/stdtypes.html'},
        {'label': 'Python Library - Text Sequence Type (str)', 'url': 'https://docs.python.org/3/library/string.html'},
        {'label': 'Python Library - Regular Expressions', 'url': 'https://docs.python.org/3/library/re.html'},
        {'label': 'Python Library - datetime', 'url': 'https://docs.python.org/3/library/datetime.html'},
        {'label': 'Python Library - collections', 'url': 'https://docs.python.org/3/library/collections.html'},
        {'label': 'Python Library - json', 'url': 'https://docs.python.org/3/library/json.html'},
        {'label': 'Python Library - os', 'url': 'https://docs.python.org/3/library/os.html'},
        {'label': 'Python Library - pathlib', 'url': 'https://docs.python.org/3/library/pathlib.html'},
        {'label': 'Python Library - unittest', 'url': 'https://docs.python.org/3/library/unittest.html'},
        {'label': 'Python Library - logging', 'url': 'https://docs.python.org/3/library/logging.html'},
        {'label': 'Python Library - sqlite3', 'url': 'https://docs.python.org/3/library/sqlite3.html'},
        {'label': 'Python Library - typing', 'url': 'https://docs.python.org/3/library/typing.html'},
        {'label': 'Python Library - argparse', 'url': 'https://docs.python.org/3/library/argparse.html'},
        {'label': 'Python Library - random', 'url': 'https://docs.python.org/3/library/random.html'},
        {'label': 'Python Library - math', 'url': 'https://docs.python.org/3/library/math.html'},
        {'label': 'Python HOWTO - Regular Expression HOWTO', 'url': 'https://docs.python.org/3/howto/regex.html'},
        {'label': 'Python HOWTO - Logging HOWTO', 'url': 'https://docs.python.org/3/howto/logging.html'},
        {'label': 'Python HOWTO - Argparse Tutorial', 'url': 'https://docs.python.org/3/howto/argparse.html'},
        {'label': 'Python HOWTO - Functional Programming', 'url': 'https://docs.python.org/3/howto/functional.html'},
        {'label': 'Python HOWTO - Sorting', 'url': 'https://docs.python.org/3/howto/sorting.html'},
        {'label': 'Python HOWTO - Descriptor Guide', 'url': 'https://docs.python.org/3/howto/descriptor.html'},
        {'label': 'Python Reference - Compound Statements', 'url': 'https://docs.python.org/3/reference/compound_stmts.html'},
        {'label': 'Python Reference - Expressions', 'url': 'https://docs.python.org/3/reference/expressions.html'},
        {'label': 'Python Reference - Data Model', 'url': 'https://docs.python.org/3/reference/datamodel.html'},
        {'label': 'W3Schools - Python Introduction', 'url': 'https://www.w3schools.com/python/python_intro.asp'},
        {'label': 'W3Schools - Python Get Started', 'url': 'https://www.w3schools.com/python/python_getstarted.asp'},
        {'label': 'W3Schools - Python Syntax', 'url': 'https://www.w3schools.com/python/python_syntax.asp'},
        {'label': 'W3Schools - Python Variables', 'url': 'https://www.w3schools.com/python/python_variables.asp'},
        {'label': 'W3Schools - Python Data Types', 'url': 'https://www.w3schools.com/python/python_datatypes.asp'},
        {'label': 'W3Schools - Python Numbers', 'url': 'https://www.w3schools.com/python/python_numbers.asp'},
        {'label': 'W3Schools - Python Strings', 'url': 'https://www.w3schools.com/python/python_strings.asp'},
        {'label': 'W3Schools - Python Booleans', 'url': 'https://www.w3schools.com/python/python_booleans.asp'},
        {'label': 'W3Schools - Python Operators', 'url': 'https://www.w3schools.com/python/python_operators.asp'},
        {'label': 'W3Schools - Python Lists', 'url': 'https://www.w3schools.com/python/python_lists.asp'},
        {'label': 'W3Schools - Python Tuples', 'url': 'https://www.w3schools.com/python/python_tuples.asp'},
        {'label': 'W3Schools - Python Sets', 'url': 'https://www.w3schools.com/python/python_sets.asp'},
        {'label': 'W3Schools - Python Dictionaries', 'url': 'https://www.w3schools.com/python/python_dictionaries.asp'},
        {'label': 'W3Schools - Python If...Else', 'url': 'https://www.w3schools.com/python/python_conditions.asp'},
        {'label': 'W3Schools - Python While Loops', 'url': 'https://www.w3schools.com/python/python_while_loops.asp'},
        {'label': 'W3Schools - Python For Loops', 'url': 'https://www.w3schools.com/python/python_for_loops.asp'},
        {'label': 'W3Schools - Python Functions', 'url': 'https://www.w3schools.com/python/python_functions.asp'},
        {'label': 'W3Schools - Python Lambda', 'url': 'https://www.w3schools.com/python/python_lambda.asp'},
        {'label': 'W3Schools — Python Comments', 'url': 'https://www.w3schools.com/python/python_comments.asp'},
        {'label': 'W3Schools — Python Casting', 'url': 'https://www.w3schools.com/python/python_casting.asp'},
        {'label': 'W3Schools — Python Strings Slicing', 'url': 'https://www.w3schools.com/python/python_strings_slicing.asp'},
        {'label': 'W3Schools — Python Strings Modify', 'url': 'https://www.w3schools.com/python/python_strings_modify.asp'},
        {'label': 'W3Schools — Python Strings Concatenate', 'url': 'https://www.w3schools.com/python/python_strings_concatenate.asp'},
        {'label': 'W3Schools — Python Strings Format', 'url': 'https://www.w3schools.com/python/python_strings_format.asp'},
        {'label': 'W3Schools — Python Strings Escape', 'url': 'https://www.w3schools.com/python/python_strings_escape.asp'},
        {'label': 'W3Schools — Python Strings Methods', 'url': 'https://www.w3schools.com/python/python_strings_methods.asp'},
        {'label': 'W3Schools — Python Lists Access', 'url': 'https://www.w3schools.com/python/python_lists_access.asp'},
        {'label': 'W3Schools — Python Lists Change', 'url': 'https://www.w3schools.com/python/python_lists_change.asp'},
        {'label': 'W3Schools — Python Lists Add', 'url': 'https://www.w3schools.com/python/python_lists_add.asp'},
        {'label': 'W3Schools — Python Lists Loop', 'url': 'https://www.w3schools.com/python/python_lists_loop.asp'},
        {'label': 'W3Schools — Python Lists Comprehension', 'url': 'https://www.w3schools.com/python/python_lists_comprehension.asp'},
        {'label': 'W3Schools — Python Lists Sort', 'url': 'https://www.w3schools.com/python/python_lists_sort.asp'},
        {'label': 'W3Schools — Python Lists Copy', 'url': 'https://www.w3schools.com/python/python_lists_copy.asp'},
        {'label': 'W3Schools — Python Lists Join', 'url': 'https://www.w3schools.com/python/python_lists_join.asp'},
        {'label': 'W3Schools — Python Lists Methods', 'url': 'https://www.w3schools.com/python/python_lists_methods.asp'},
        {'label': 'W3Schools — Python Tuples Access', 'url': 'https://www.w3schools.com/python/python_tuples_access.asp'},
        {'label': 'W3Schools — Python Tuples Update', 'url': 'https://www.w3schools.com/python/python_tuples_update.asp'},
        {'label': 'W3Schools — Python Tuples Unpack', 'url': 'https://www.w3schools.com/python/python_tuples_unpack.asp'},
        {'label': 'W3Schools — Python Tuples Loop', 'url': 'https://www.w3schools.com/python/python_tuples_loop.asp'},
        {'label': 'W3Schools — Python Tuples Join', 'url': 'https://www.w3schools.com/python/python_tuples_join.asp'},
        {'label': 'W3Schools — Python Tuples Methods', 'url': 'https://www.w3schools.com/python/python_tuples_methods.asp'},
        {'label': 'W3Schools — Python Sets Access', 'url': 'https://www.w3schools.com/python/python_sets_access.asp'},
        {'label': 'W3Schools — Python Sets Add', 'url': 'https://www.w3schools.com/python/python_sets_add.asp'},
        {'label': 'W3Schools — Python Sets Remove', 'url': 'https://www.w3schools.com/python/python_sets_remove.asp'},
        {'label': 'W3Schools — Python Sets Loop', 'url': 'https://www.w3schools.com/python/python_sets_loop.asp'},
        {'label': 'W3Schools — Python Sets Join', 'url': 'https://www.w3schools.com/python/python_sets_join.asp'},
        {'label': 'W3Schools — Python Sets Methods', 'url': 'https://www.w3schools.com/python/python_sets_methods.asp'},
        {'label': 'W3Schools — Python Dictionaries Access', 'url': 'https://www.w3schools.com/python/python_dictionaries_access.asp'},
        {'label': 'W3Schools — Python Dictionaries Change', 'url': 'https://www.w3schools.com/python/python_dictionaries_change.asp'},
        {'label': 'W3Schools — Python Dictionaries Add', 'url': 'https://www.w3schools.com/python/python_dictionaries_add.asp'},
        {'label': 'W3Schools — Python Dictionaries Loop', 'url': 'https://www.w3schools.com/python/python_dictionaries_loop.asp'},
        {'label': 'W3Schools — Python Dictionaries Copy', 'url': 'https://www.w3schools.com/python/python_dictionaries_copy.asp'},
        {'label': 'W3Schools — Python Dictionaries Nested', 'url': 'https://www.w3schools.com/python/python_dictionaries_nested.asp'},
        {'label': 'W3Schools — Python Dictionaries Methods', 'url': 'https://www.w3schools.com/python/python_dictionaries_methods.asp'},
        {'label': 'W3Schools — Python If Else', 'url': 'https://www.w3schools.com/python/python_if_else.asp'},
        {'label': 'W3Schools — Python Arrays', 'url': 'https://www.w3schools.com/python/python_arrays.asp'},
        {'label': 'W3Schools — Python Classes', 'url': 'https://www.w3schools.com/python/python_classes.asp'},
        {'label': 'W3Schools — Python Inheritance', 'url': 'https://www.w3schools.com/python/python_inheritance.asp'},
        {'label': 'W3Schools — Python Iterators', 'url': 'https://www.w3schools.com/python/python_iterators.asp'},
        {'label': 'W3Schools — Python Polymorphism', 'url': 'https://www.w3schools.com/python/python_polymorphism.asp'},
        {'label': 'W3Schools — Python Scope', 'url': 'https://www.w3schools.com/python/python_scope.asp'},
        {'label': 'W3Schools — Python Modules', 'url': 'https://www.w3schools.com/python/python_modules.asp'},
        {'label': 'W3Schools — Python Datetime', 'url': 'https://www.w3schools.com/python/python_datetime.asp'},
        {'label': 'W3Schools — Python Math', 'url': 'https://www.w3schools.com/python/python_math.asp'},
        {'label': 'W3Schools — Python Json', 'url': 'https://www.w3schools.com/python/python_json.asp'},
        {'label': 'W3Schools — Python Regex', 'url': 'https://www.w3schools.com/python/python_regex.asp'},
        {'label': 'W3Schools — Python Pip', 'url': 'https://www.w3schools.com/python/python_pip.asp'},
        {'label': 'W3Schools — Python Try Except', 'url': 'https://www.w3schools.com/python/python_try_except.asp'},
        {'label': 'W3Schools — Python User Input', 'url': 'https://www.w3schools.com/python/python_user_input.asp'},
        {'label': 'W3Schools — Python String Formatting', 'url': 'https://www.w3schools.com/python/python_string_formatting.asp'},
        {'label': 'W3Schools — Python File Handling', 'url': 'https://www.w3schools.com/python/python_file_handling.asp'},
        {'label': 'Python docs — Itertools', 'url': 'https://docs.python.org/3/library/itertools.html'},
        {'label': 'Python docs — Sys', 'url': 'https://docs.python.org/3/library/sys.html'},
        {'label': 'Python docs — Asyncio Task', 'url': 'https://docs.python.org/3/library/asyncio-task.html'},
    ],
    "javascript": [
        {'label': 'MDN - JavaScript Guide: Introduction', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Introduction'},
        {'label': 'MDN - JavaScript Guide: Grammar and types', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Grammar_and_types'},
        {'label': 'MDN - JavaScript Guide: Control flow and error handling', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Control_flow_and_error_handling'},
        {'label': 'MDN - JavaScript Guide: Loops and iteration', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Loops_and_iteration'},
        {'label': 'MDN - JavaScript Guide: Functions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Functions'},
        {'label': 'MDN - JavaScript Guide: Expressions and Operators', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Expressions_and_Operators'},
        {'label': 'MDN - JavaScript Guide: Numbers and dates', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Numbers_and_dates'},
        {'label': 'MDN - JavaScript Guide: Text formatting', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Text_formatting'},
        {'label': 'MDN - JavaScript Guide: Regular expressions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Regular_expressions'},
        {'label': 'MDN - JavaScript Guide: Indexed collections', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Indexed_collections'},
        {'label': 'MDN - JavaScript Guide: Keyed collections', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Keyed_collections'},
        {'label': 'MDN - JavaScript Guide: Working with objects', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Working_with_objects'},
        {'label': 'MDN - JavaScript Guide: Details of the Object Model', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Details_of_the_Object_Model'},
        {'label': 'MDN - JavaScript Guide: Using classes', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_classes'},
        {'label': 'MDN - JavaScript Guide: Iterators and generators', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Iterators_and_generators'},
        {'label': 'MDN - JavaScript Guide: Modules', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules'},
        {'label': 'MDN - JavaScript Guide: Using promises', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises'},
        {'label': 'MDN - JavaScript Guide: Meta programming', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Meta_programming'},
        {'label': 'MDN - Array', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array'},
        {'label': 'MDN - Array.prototype.map()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/map'},
        {'label': 'MDN - Array.prototype.filter()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/filter'},
        {'label': 'MDN - Array.prototype.reduce()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/reduce'},
        {'label': 'MDN - Object', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object'},
        {'label': 'MDN - String', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String'},
        {'label': 'MDN - Number', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number'},
        {'label': 'MDN - Math', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math'},
        {'label': 'MDN - JSON', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON'},
        {'label': 'MDN - Promise', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise'},
        {'label': 'MDN - Date', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date'},
        {'label': 'MDN - Map', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map'},
        {'label': 'MDN - Set', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Set'},
        {'label': 'MDN - Function', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Function'},
        {'label': 'MDN - Boolean', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Boolean'},
        {'label': 'MDN - Error', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error'},
        {'label': 'MDN - Fetch API', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API'},
        {'label': 'MDN - Document Object Model', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model'},
        {'label': 'MDN - Event', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Event'},
        {'label': 'MDN - Storage', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Storage'},
        {'label': 'MDN - HTMLElement', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement'},
        {'label': 'MDN - HTMLFormElement', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement'},
        {'label': 'MDN - XMLHttpRequest', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest'},
        {'label': 'W3Schools - JavaScript Introduction', 'url': 'https://www.w3schools.com/js/js_intro.asp'},
        {'label': 'W3Schools - JavaScript Syntax', 'url': 'https://www.w3schools.com/js/js_syntax.asp'},
        {'label': 'W3Schools - JavaScript Variables', 'url': 'https://www.w3schools.com/js/js_variables.asp'},
        {'label': 'W3Schools - JavaScript Let', 'url': 'https://www.w3schools.com/js/js_let.asp'},
        {'label': 'W3Schools - JavaScript Const', 'url': 'https://www.w3schools.com/js/js_const.asp'},
        {'label': 'W3Schools - JavaScript Operators', 'url': 'https://www.w3schools.com/js/js_operators.asp'},
        {'label': 'W3Schools - JavaScript Data Types', 'url': 'https://www.w3schools.com/js/js_datatypes.asp'},
        {'label': 'W3Schools - JavaScript Functions', 'url': 'https://www.w3schools.com/js/js_functions.asp'},
        {'label': 'W3Schools - JavaScript Objects', 'url': 'https://www.w3schools.com/js/js_objects.asp'},
        {'label': 'W3Schools - JavaScript Events', 'url': 'https://www.w3schools.com/js/js_events.asp'},
        {'label': 'W3Schools - JavaScript Strings', 'url': 'https://www.w3schools.com/js/js_strings.asp'},
        {'label': 'W3Schools - JavaScript Arrays', 'url': 'https://www.w3schools.com/js/js_arrays.asp'},
        {'label': 'W3Schools - JavaScript Array Methods', 'url': 'https://www.w3schools.com/js/js_array_methods.asp'},
        {'label': 'W3Schools - JavaScript Array Sort', 'url': 'https://www.w3schools.com/js/js_array_sort.asp'},
        {'label': 'W3Schools - JavaScript If Else', 'url': 'https://www.w3schools.com/js/js_if_else.asp'},
        {'label': 'W3Schools — Js Whereto', 'url': 'https://www.w3schools.com/js/js_whereto.asp'},
        {'label': 'W3Schools — Js Output', 'url': 'https://www.w3schools.com/js/js_output.asp'},
        {'label': 'W3Schools — Js Statements', 'url': 'https://www.w3schools.com/js/js_statements.asp'},
        {'label': 'W3Schools — Js Comments', 'url': 'https://www.w3schools.com/js/js_comments.asp'},
        {'label': 'W3Schools — Js Arithmetic', 'url': 'https://www.w3schools.com/js/js_arithmetic.asp'},
        {'label': 'W3Schools — Js Assignment', 'url': 'https://www.w3schools.com/js/js_assignment.asp'},
        {'label': 'W3Schools — Js String Methods', 'url': 'https://www.w3schools.com/js/js_string_methods.asp'},
        {'label': 'W3Schools — Js String Search', 'url': 'https://www.w3schools.com/js/js_string_search.asp'},
        {'label': 'W3Schools — Js String Templates', 'url': 'https://www.w3schools.com/js/js_string_templates.asp'},
        {'label': 'W3Schools — Js Numbers', 'url': 'https://www.w3schools.com/js/js_numbers.asp'},
        {'label': 'W3Schools — Js Array Iteration', 'url': 'https://www.w3schools.com/js/js_array_iteration.asp'},
        {'label': 'W3Schools — Js Dates', 'url': 'https://www.w3schools.com/js/js_dates.asp'},
        {'label': 'W3Schools — Js Date Formats', 'url': 'https://www.w3schools.com/js/js_date_formats.asp'},
        {'label': 'W3Schools — Js Date Methods', 'url': 'https://www.w3schools.com/js/js_date_methods.asp'},
        {'label': 'W3Schools — Js Math', 'url': 'https://www.w3schools.com/js/js_math.asp'},
        {'label': 'W3Schools — Js Random', 'url': 'https://www.w3schools.com/js/js_random.asp'},
        {'label': 'W3Schools — Js Booleans', 'url': 'https://www.w3schools.com/js/js_booleans.asp'},
        {'label': 'W3Schools — Js Comparisons', 'url': 'https://www.w3schools.com/js/js_comparisons.asp'},
        {'label': 'W3Schools — Js Switch', 'url': 'https://www.w3schools.com/js/js_switch.asp'},
        {'label': 'W3Schools — Js Loop For', 'url': 'https://www.w3schools.com/js/js_loop_for.asp'},
        {'label': 'W3Schools — Js Loop Forin', 'url': 'https://www.w3schools.com/js/js_loop_forin.asp'},
        {'label': 'W3Schools — Js Loop Forof', 'url': 'https://www.w3schools.com/js/js_loop_forof.asp'},
        {'label': 'W3Schools — Js Loop While', 'url': 'https://www.w3schools.com/js/js_loop_while.asp'},
        {'label': 'W3Schools — Js Break', 'url': 'https://www.w3schools.com/js/js_break.asp'},
        {'label': 'W3Schools — Js Iterables', 'url': 'https://www.w3schools.com/js/js_iterables.asp'},
        {'label': 'W3Schools — Js Sets', 'url': 'https://www.w3schools.com/js/js_sets.asp'},
        {'label': 'W3Schools — Js Maps', 'url': 'https://www.w3schools.com/js/js_maps.asp'},
        {'label': 'W3Schools — Js Typeof', 'url': 'https://www.w3schools.com/js/js_typeof.asp'},
        {'label': 'W3Schools — Js Type Conversion', 'url': 'https://www.w3schools.com/js/js_type_conversion.asp'},
        {'label': 'W3Schools — Js Bitwise', 'url': 'https://www.w3schools.com/js/js_bitwise.asp'},
        {'label': 'W3Schools — Js Regexp', 'url': 'https://www.w3schools.com/js/js_regexp.asp'},
        {'label': 'W3Schools — Js Errors', 'url': 'https://www.w3schools.com/js/js_errors.asp'},
        {'label': 'W3Schools — Js Scope', 'url': 'https://www.w3schools.com/js/js_scope.asp'},
        {'label': 'W3Schools — Js Hoisting', 'url': 'https://www.w3schools.com/js/js_hoisting.asp'},
        {'label': 'W3Schools — Js Strict', 'url': 'https://www.w3schools.com/js/js_strict.asp'},
        {'label': 'W3Schools — Js This', 'url': 'https://www.w3schools.com/js/js_this.asp'},
        {'label': 'W3Schools — Js Arrow Function', 'url': 'https://www.w3schools.com/js/js_arrow_function.asp'},
        {'label': 'W3Schools — Js Classes', 'url': 'https://www.w3schools.com/js/js_classes.asp'},
        {'label': 'W3Schools — Js Modules', 'url': 'https://www.w3schools.com/js/js_modules.asp'},
        {'label': 'W3Schools — Js Json', 'url': 'https://www.w3schools.com/js/js_json.asp'},
        {'label': 'W3Schools — Js Debugging', 'url': 'https://www.w3schools.com/js/js_debugging.asp'},
        {'label': 'W3Schools — Js Best Practices', 'url': 'https://www.w3schools.com/js/js_best_practices.asp'},
        {'label': 'W3Schools — Js Mistakes', 'url': 'https://www.w3schools.com/js/js_mistakes.asp'},
        {'label': 'W3Schools — Js Performance', 'url': 'https://www.w3schools.com/js/js_performance.asp'},
        {'label': 'W3Schools — Js Reserved', 'url': 'https://www.w3schools.com/js/js_reserved.asp'},
        {'label': 'W3Schools — Js Versions', 'url': 'https://www.w3schools.com/js/js_versions.asp'},
        {'label': 'W3Schools — Js Es5', 'url': 'https://www.w3schools.com/js/js_es5.asp'},
        {'label': 'W3Schools — Js Es6', 'url': 'https://www.w3schools.com/js/js_es6.asp'},
        {'label': 'W3Schools — Js 2016', 'url': 'https://www.w3schools.com/js/js_2016.asp'},
        {'label': 'W3Schools — Js 2017', 'url': 'https://www.w3schools.com/js/js_2017.asp'},
        {'label': 'W3Schools — Js 2018', 'url': 'https://www.w3schools.com/js/js_2018.asp'},
        {'label': 'W3Schools — Js 2019', 'url': 'https://www.w3schools.com/js/js_2019.asp'},
        {'label': 'W3Schools — Js 2020', 'url': 'https://www.w3schools.com/js/js_2020.asp'},
        {'label': 'W3Schools — Js 2021', 'url': 'https://www.w3schools.com/js/js_2021.asp'},
        {'label': 'W3Schools — Js 2022', 'url': 'https://www.w3schools.com/js/js_2022.asp'},
        {'label': 'W3Schools — Js 2023', 'url': 'https://www.w3schools.com/js/js_2023.asp'},
    ],
    "data": [
        {'label': 'W3Schools - SQL Introduction', 'url': 'https://www.w3schools.com/sql/sql_intro.asp'},
        {'label': 'W3Schools - SQL Syntax', 'url': 'https://www.w3schools.com/sql/sql_syntax.asp'},
        {'label': 'W3Schools - SQL SELECT', 'url': 'https://www.w3schools.com/sql/sql_select.asp'},
        {'label': 'W3Schools - SQL DISTINCT', 'url': 'https://www.w3schools.com/sql/sql_distinct.asp'},
        {'label': 'W3Schools - SQL WHERE', 'url': 'https://www.w3schools.com/sql/sql_where.asp'},
        {'label': 'W3Schools - SQL AND, OR, NOT', 'url': 'https://www.w3schools.com/sql/sql_and_or.asp'},
        {'label': 'W3Schools - SQL ORDER BY', 'url': 'https://www.w3schools.com/sql/sql_orderby.asp'},
        {'label': 'W3Schools - SQL INSERT INTO', 'url': 'https://www.w3schools.com/sql/sql_insert.asp'},
        {'label': 'W3Schools - SQL UPDATE', 'url': 'https://www.w3schools.com/sql/sql_update.asp'},
        {'label': 'W3Schools - SQL DELETE', 'url': 'https://www.w3schools.com/sql/sql_delete.asp'},
        {'label': 'W3Schools - SQL TOP / LIMIT', 'url': 'https://www.w3schools.com/sql/sql_top.asp'},
        {'label': 'W3Schools - SQL MIN and MAX', 'url': 'https://www.w3schools.com/sql/sql_min_max.asp'},
        {'label': 'W3Schools - SQL COUNT, AVG, SUM', 'url': 'https://www.w3schools.com/sql/sql_count_avg_sum.asp'},
        {'label': 'W3Schools - SQL LIKE', 'url': 'https://www.w3schools.com/sql/sql_like.asp'},
        {'label': 'W3Schools - SQL Wildcards', 'url': 'https://www.w3schools.com/sql/sql_wildcards.asp'},
        {'label': 'W3Schools - SQL IN', 'url': 'https://www.w3schools.com/sql/sql_in.asp'},
        {'label': 'W3Schools - SQL BETWEEN', 'url': 'https://www.w3schools.com/sql/sql_between.asp'},
        {'label': 'W3Schools - SQL Aliases', 'url': 'https://www.w3schools.com/sql/sql_alias.asp'},
        {'label': 'W3Schools - SQL Joins', 'url': 'https://www.w3schools.com/sql/sql_join.asp'},
        {'label': 'W3Schools - SQL INNER JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_inner.asp'},
        {'label': 'W3Schools - SQL LEFT JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_left.asp'},
        {'label': 'W3Schools - SQL RIGHT JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_right.asp'},
        {'label': 'W3Schools - SQL FULL JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_full.asp'},
        {'label': 'W3Schools - SQL UNION', 'url': 'https://www.w3schools.com/sql/sql_union.asp'},
        {'label': 'W3Schools - SQL GROUP BY', 'url': 'https://www.w3schools.com/sql/sql_groupby.asp'},
        {'label': 'W3Schools - SQL HAVING', 'url': 'https://www.w3schools.com/sql/sql_having.asp'},
        {'label': 'W3Schools - SQL EXISTS', 'url': 'https://www.w3schools.com/sql/sql_exists.asp'},
        {'label': 'W3Schools - SQL ANY and ALL', 'url': 'https://www.w3schools.com/sql/sql_any_all.asp'},
        {'label': 'W3Schools - SQL CASE', 'url': 'https://www.w3schools.com/sql/sql_case.asp'},
        {'label': 'W3Schools - SQL NULL Values', 'url': 'https://www.w3schools.com/sql/sql_isnull.asp'},
        {'label': 'pandas - Reshaping and pivot tables', 'url': 'https://pandas.pydata.org/docs/user_guide/reshaping.html'},
        {'label': 'pandas - 10 Minutes to pandas', 'url': 'https://pandas.pydata.org/docs/user_guide/10min.html'},
        {'label': 'pandas - Intro to Data Structures', 'url': 'https://pandas.pydata.org/docs/user_guide/dsintro.html'},
        {'label': 'pandas - DataFrame reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.html'},
        {'label': 'pandas - read_csv reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html'},
        {'label': 'pandas - Group By: split-apply-combine', 'url': 'https://pandas.pydata.org/docs/user_guide/groupby.html'},
        {'label': 'pandas - Merge, join, concatenate', 'url': 'https://pandas.pydata.org/docs/user_guide/merging.html'},
        {'label': 'pandas - Visualization', 'url': 'https://pandas.pydata.org/docs/user_guide/visualization.html'},
        {'label': 'pandas - Working with missing data', 'url': 'https://pandas.pydata.org/docs/user_guide/missing_data.html'},
        {'label': 'pandas - IO tools', 'url': 'https://pandas.pydata.org/docs/user_guide/io.html'},
        {'label': 'NumPy - Absolute beginners guide', 'url': 'https://numpy.org/doc/stable/user/absolute_beginners.html'},
        {'label': 'NumPy - Quickstart tutorial', 'url': 'https://numpy.org/doc/stable/user/quickstart.html'},
        {'label': 'NumPy - numpy.array', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.array.html'},
        {'label': 'NumPy - Broadcasting', 'url': 'https://numpy.org/doc/stable/user/basics.broadcasting.html'},
        {'label': 'Kaggle Learn - Pandas', 'url': 'https://www.kaggle.com/learn/pandas'},
        {'label': 'Kaggle Learn - Intro to SQL', 'url': 'https://www.kaggle.com/learn/intro-to-sql'},
        {'label': 'Kaggle Learn - Data Visualization', 'url': 'https://www.kaggle.com/learn/data-visualization'},
        {'label': 'Kaggle Learn - Data Cleaning', 'url': 'https://www.kaggle.com/learn/data-cleaning'},
        {'label': 'SQLBolt - SELECT queries: introduction', 'url': 'https://sqlbolt.com/lesson/select_queries_introduction'},
        {'label': 'SQLBolt - SELECT queries with constraints', 'url': 'https://sqlbolt.com/lesson/select_queries_with_constraints'},
        {'label': 'SQLBolt - SELECT queries with joins', 'url': 'https://sqlbolt.com/lesson/select_queries_with_joins'},
        {'label': 'SQLBolt - SELECT queries with aggregates', 'url': 'https://sqlbolt.com/lesson/select_queries_with_aggregates'},
        {'label': 'freeCodeCamp - Data Analysis with Python', 'url': 'https://www.freecodecamp.org/learn/data-analysis-with-python/'},
        {'label': 'freeCodeCamp - Relational Database', 'url': 'https://www.freecodecamp.org/learn/relational-database/'},
        {'label': 'Matplotlib - pyplot summary', 'url': 'https://matplotlib.org/stable/api/pyplot_summary.html'},
        {'label': 'Matplotlib - Simple Plot example', 'url': 'https://matplotlib.org/stable/gallery/lines_bars_and_markers/simple_plot.html'},
        {'label': 'W3Schools - SQL CREATE DATABASE', 'url': 'https://www.w3schools.com/sql/sql_create_db.asp'},
        {'label': 'W3Schools - SQL CREATE TABLE', 'url': 'https://www.w3schools.com/sql/sql_create_table.asp'},
        {'label': 'W3Schools - SQL DROP TABLE', 'url': 'https://www.w3schools.com/sql/sql_drop_table.asp'},
        {'label': 'W3Schools - SQL ALTER TABLE', 'url': 'https://www.w3schools.com/sql/sql_alter.asp'},
        {'label': 'W3Schools - SQL Constraints', 'url': 'https://www.w3schools.com/sql/sql_constraints.asp'},
        {'label': 'W3Schools - SQL PRIMARY KEY', 'url': 'https://www.w3schools.com/sql/sql_primarykey.asp'},
        {'label': 'W3Schools - SQL FOREIGN KEY', 'url': 'https://www.w3schools.com/sql/sql_foreignkey.asp'},
        {'label': 'W3Schools - SQL CHECK', 'url': 'https://www.w3schools.com/sql/sql_check.asp'},
        {'label': 'W3Schools - SQL DEFAULT', 'url': 'https://www.w3schools.com/sql/sql_default.asp'},
        {'label': 'W3Schools - SQL CREATE INDEX', 'url': 'https://www.w3schools.com/sql/sql_create_index.asp'},
        {'label': 'W3Schools - SQL AUTO INCREMENT', 'url': 'https://www.w3schools.com/sql/sql_autoincrement.asp'},
        {'label': 'W3Schools - SQL Dates', 'url': 'https://www.w3schools.com/sql/sql_dates.asp'},
        {'label': 'W3Schools - SQL CREATE VIEW', 'url': 'https://www.w3schools.com/sql/sql_view.asp'},
        {'label': 'W3Schools - SQL Injection', 'url': 'https://www.w3schools.com/sql/sql_injection.asp'},
        {'label': 'W3Schools - SQL Hosting', 'url': 'https://www.w3schools.com/sql/sql_hosting.asp'},
        {'label': 'pandas - Working with text data', 'url': 'https://pandas.pydata.org/docs/user_guide/text.html'},
        {'label': 'pandas - Time series / date functionality', 'url': 'https://pandas.pydata.org/docs/user_guide/timeseries.html'},
        {'label': 'pandas - Categorical data', 'url': 'https://pandas.pydata.org/docs/user_guide/categorical.html'},
        {'label': 'pandas - read_excel reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html'},
        {'label': 'pandas - DataFrame.groupby reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.groupby.html'},
        {'label': 'pandas - DataFrame.merge reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.merge.html'},
        {'label': 'pandas - DataFrame.pivot_table reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.pivot_table.html'},
        {'label': 'scikit-learn - Linear Models', 'url': 'https://scikit-learn.org/stable/modules/linear_model.html'},
        {'label': 'scikit-learn - Preprocessing data', 'url': 'https://scikit-learn.org/stable/modules/preprocessing.html'},
        {'label': 'scikit-learn - train_test_split', 'url': 'https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html'},
        {'label': 'scikit-learn - Clustering', 'url': 'https://scikit-learn.org/stable/modules/clustering.html'},
        {'label': 'scikit-learn - Ensemble methods', 'url': 'https://scikit-learn.org/stable/modules/ensemble.html'},
        {'label': 'Kaggle Learn - Intro to Machine Learning', 'url': 'https://www.kaggle.com/learn/intro-to-machine-learning'},
        {'label': 'W3Schools — Sql Select Into', 'url': 'https://www.w3schools.com/sql/sql_select_into.asp'},
        {'label': 'W3Schools — Sql Insert Into Select', 'url': 'https://www.w3schools.com/sql/sql_insert_into_select.asp'},
        {'label': 'W3Schools — Sql Stored Procedures', 'url': 'https://www.w3schools.com/sql/sql_stored_procedures.asp'},
        {'label': 'W3Schools — Sql Comments', 'url': 'https://www.w3schools.com/sql/sql_comments.asp'},
        {'label': 'W3Schools — Sql Operators', 'url': 'https://www.w3schools.com/sql/sql_operators.asp'},
        {'label': 'W3Schools — Sql Drop Db', 'url': 'https://www.w3schools.com/sql/sql_drop_db.asp'},
        {'label': 'W3Schools — Sql Unique', 'url': 'https://www.w3schools.com/sql/sql_unique.asp'},
        {'label': 'W3Schools — Sql Ref Keywords', 'url': 'https://www.w3schools.com/sql/sql_ref_keywords.asp'},
        {'label': 'pandas — Basics', 'url': 'https://pandas.pydata.org/docs/user_guide/basics.html'},
        {'label': 'pandas — Cookbook', 'url': 'https://pandas.pydata.org/docs/user_guide/cookbook.html'},
        {'label': 'pandas — Indexing', 'url': 'https://pandas.pydata.org/docs/user_guide/indexing.html'},
        {'label': 'pandas — Style', 'url': 'https://pandas.pydata.org/docs/user_guide/style.html'},
        {'label': 'pandas — Options', 'url': 'https://pandas.pydata.org/docs/user_guide/options.html'},
        {'label': 'pandas — Window', 'url': 'https://pandas.pydata.org/docs/user_guide/window.html'},
        {'label': 'pandas — Sparse', 'url': 'https://pandas.pydata.org/docs/user_guide/sparse.html'},
        {'label': 'pandas — Gotchas', 'url': 'https://pandas.pydata.org/docs/user_guide/gotchas.html'},
        {'label': 'pandas — Enhancingperf', 'url': 'https://pandas.pydata.org/docs/user_guide/enhancingperf.html'},
        {'label': 'pandas — Scale', 'url': 'https://pandas.pydata.org/docs/user_guide/scale.html'},
        {'label': 'scikit-learn — Tree', 'url': 'https://scikit-learn.org/stable/modules/tree.html'},
        {'label': 'scikit-learn — Svm', 'url': 'https://scikit-learn.org/stable/modules/svm.html'},
        {'label': 'scikit-learn — Neighbors', 'url': 'https://scikit-learn.org/stable/modules/neighbors.html'},
        {'label': 'scikit-learn — Decomposition', 'url': 'https://scikit-learn.org/stable/modules/decomposition.html'},
        {'label': 'scikit-learn — Metrics', 'url': 'https://scikit-learn.org/stable/modules/metrics.html'},
        {'label': 'scikit-learn — Pipeline', 'url': 'https://scikit-learn.org/stable/modules/pipeline.html'},
        {'label': 'scikit-learn — Feature Extraction', 'url': 'https://scikit-learn.org/stable/modules/feature_extraction.html'},
        {'label': 'scikit-learn — Feature Selection', 'url': 'https://scikit-learn.org/stable/modules/feature_selection.html'},
        {'label': 'scikit-learn — Naive Bayes', 'url': 'https://scikit-learn.org/stable/modules/naive_bayes.html'},
        {'label': 'scikit-learn — Gaussian Process', 'url': 'https://scikit-learn.org/stable/modules/gaussian_process.html'},
        {'label': 'scikit-learn — Cross Decomposition', 'url': 'https://scikit-learn.org/stable/modules/cross_decomposition.html'},
        {'label': 'scikit-learn — Isotonic', 'url': 'https://scikit-learn.org/stable/modules/isotonic.html'},
        {'label': 'scikit-learn — Kernel Approximation', 'url': 'https://scikit-learn.org/stable/modules/kernel_approximation.html'},
        {'label': 'scikit-learn — Kernel Ridge', 'url': 'https://scikit-learn.org/stable/modules/kernel_ridge.html'},
        {'label': 'scikit-learn — Manifold', 'url': 'https://scikit-learn.org/stable/modules/manifold.html'},
        {'label': 'scikit-learn — Mixture', 'url': 'https://scikit-learn.org/stable/modules/mixture.html'},
        {'label': 'scikit-learn — Multiclass', 'url': 'https://scikit-learn.org/stable/modules/multiclass.html'},
        {'label': 'scikit-learn — Semi Supervised', 'url': 'https://scikit-learn.org/stable/modules/semi_supervised.html'},
        {'label': 'scikit-learn — Calibration', 'url': 'https://scikit-learn.org/stable/modules/calibration.html'},
        {'label': 'scikit-learn — Compose', 'url': 'https://scikit-learn.org/stable/modules/compose.html'},
        {'label': 'scikit-learn — Impute', 'url': 'https://scikit-learn.org/stable/modules/impute.html'},
        {'label': 'scikit-learn — Covariance', 'url': 'https://scikit-learn.org/stable/modules/covariance.html'},
        {'label': 'NumPy — Basics.Indexing', 'url': 'https://numpy.org/doc/stable/user/basics.indexing.html'},
        {'label': 'NumPy — Basics.Creation', 'url': 'https://numpy.org/doc/stable/user/basics.creation.html'},
        {'label': 'NumPy — Basics.Io', 'url': 'https://numpy.org/doc/stable/user/basics.io.html'},
        {'label': 'NumPy — Basics.Dispatch', 'url': 'https://numpy.org/doc/stable/user/basics.dispatch.html'},
        {'label': 'NumPy — Basics.Ufuncs', 'url': 'https://numpy.org/doc/stable/user/basics.ufuncs.html'},
        {'label': 'NumPy — Basics.Rec', 'url': 'https://numpy.org/doc/stable/user/basics.rec.html'},
        {'label': 'NumPy — Basics.Subclassing', 'url': 'https://numpy.org/doc/stable/user/basics.subclassing.html'},
        {'label': 'NumPy — Basics.Strings', 'url': 'https://numpy.org/doc/stable/user/basics.strings.html'},
        {'label': 'NumPy — Numpy.Mean', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.mean.html'},
        {'label': 'NumPy — Numpy.Sum', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.sum.html'},
        {'label': 'NumPy — Numpy.Reshape', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.reshape.html'},
        {'label': 'NumPy — Numpy.Concatenate', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.concatenate.html'},
        {'label': 'NumPy — Numpy.Sort', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.sort.html'},
        {'label': 'NumPy — Numpy.Unique', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.unique.html'},
        {'label': 'NumPy — Numpy.Linspace', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.linspace.html'},
        {'label': 'NumPy — Numpy.Arange', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.arange.html'},
        {'label': 'NumPy — Numpy.Zeros', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.zeros.html'},
        {'label': 'NumPy — Numpy.Ones', 'url': 'https://numpy.org/doc/stable/reference/generated/numpy.ones.html'},
        {'label': 'Matplotlib — Figure', 'url': 'https://matplotlib.org/stable/users/explain/figure.html'},
        {'label': 'Matplotlib — Pyplot', 'url': 'https://matplotlib.org/stable/tutorials/introductory/pyplot.html'},
        {'label': 'Matplotlib — Images', 'url': 'https://matplotlib.org/stable/tutorials/introductory/images.html'},
        {'label': 'Matplotlib — Customizing', 'url': 'https://matplotlib.org/stable/tutorials/introductory/customizing.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Plot', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.plot.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Scatter', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.scatter.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Bar', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.bar.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Hist', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.hist.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Pie', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.pie.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Legend', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.legend.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Savefig', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.savefig.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Title', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.title.html'},
        {'label': 'Matplotlib — Matplotlib.Pyplot.Xlabel', 'url': 'https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.xlabel.html'},
        {'label': 'Kaggle — Intro To Deep Learning', 'url': 'https://www.kaggle.com/learn/intro-to-deep-learning'},
        {'label': 'Kaggle — Feature Engineering', 'url': 'https://www.kaggle.com/learn/feature-engineering'},
        {'label': 'Kaggle — Intermediate Machine Learning', 'url': 'https://www.kaggle.com/learn/intermediate-machine-learning'},
        {'label': 'Kaggle — Advanced Sql', 'url': 'https://www.kaggle.com/learn/advanced-sql'},
        {'label': 'Kaggle — Geospatial Analysis', 'url': 'https://www.kaggle.com/learn/geospatial-analysis'},
        {'label': 'Kaggle — Time Series', 'url': 'https://www.kaggle.com/learn/time-series'},
        {'label': 'Kaggle — Natural Language Processing', 'url': 'https://www.kaggle.com/learn/natural-language-processing'},
        {'label': 'Kaggle — Computer Vision', 'url': 'https://www.kaggle.com/learn/computer-vision'},
        {'label': 'Kaggle — Machine Learning Explainability', 'url': 'https://www.kaggle.com/learn/machine-learning-explainability'},
        {'label': 'Kaggle — Intro To Programming', 'url': 'https://www.kaggle.com/learn/intro-to-programming'},
        {'label': 'Kaggle — Python', 'url': 'https://www.kaggle.com/learn/python'},
        {'label': 'W3Schools — Pandas Getting Started', 'url': 'https://www.w3schools.com/python/pandas_getting_started.asp'},
        {'label': 'W3Schools — Pandas Series', 'url': 'https://www.w3schools.com/python/pandas_series.asp'},
    ],
    "default": [
        {'label': 'MDN - Heading elements', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/heading_elements'},
        {'label': 'MDN - HTML elements reference', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element'},
        {'label': 'MDN - <a>: the Anchor element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/a'},
        {'label': 'MDN - <img>: the Image Embed element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/img'},
        {'label': 'MDN - <form>: the Form element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/form'},
        {'label': 'MDN - <input>: the Input element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/input'},
        {'label': 'MDN - <table>: the Table element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/table'},
        {'label': 'MDN - <ul>: the Unordered List element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ul'},
        {'label': 'MDN - <button>: the Button element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/button'},
        {'label': 'MDN - <select>: the Select element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/select'},
        {'label': 'MDN - CSS colors', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_colors'},
        {'label': 'MDN - CSS selectors', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_selectors'},
        {'label': 'MDN - CSS box model', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/box_model'},
        {'label': 'MDN - CSS color values', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/color_value'},
        {'label': 'MDN - CSS font', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/font'},
        {'label': 'MDN - CSS flexible box layout', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_flexible_box_layout'},
        {'label': 'MDN - CSS grid layout', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_grid_layout'},
        {'label': 'MDN - Using media queries', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/Media_Queries/Using_media_queries'},
        {'label': 'MDN - Using CSS transitions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_transitions/Using_CSS_transitions'},
        {'label': 'MDN - Using CSS animations', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_animations/Using_CSS_animations'},
        {'label': 'MDN - CSS position', 'url': 'https://developer.mozilla.org/en-US/docs/Web/CSS/position'},
        {'label': 'W3Schools - HTML Introduction', 'url': 'https://www.w3schools.com/html/html_intro.asp'},
        {'label': 'W3Schools - HTML Elements', 'url': 'https://www.w3schools.com/html/html_elements.asp'},
        {'label': 'W3Schools - HTML Headings', 'url': 'https://www.w3schools.com/html/html_headings.asp'},
        {'label': 'W3Schools - HTML Paragraphs', 'url': 'https://www.w3schools.com/html/html_paragraphs.asp'},
        {'label': 'W3Schools - HTML Links', 'url': 'https://www.w3schools.com/html/html_links.asp'},
        {'label': 'W3Schools - HTML Images', 'url': 'https://www.w3schools.com/html/html_images.asp'},
        {'label': 'W3Schools - HTML Lists', 'url': 'https://www.w3schools.com/html/html_lists.asp'},
        {'label': 'W3Schools - HTML Tables', 'url': 'https://www.w3schools.com/html/html_tables.asp'},
        {'label': 'W3Schools - HTML Forms', 'url': 'https://www.w3schools.com/html/html_forms.asp'},
        {'label': 'W3Schools - HTML Input Types', 'url': 'https://www.w3schools.com/html/html_form_input_types.asp'},
        {'label': 'W3Schools - HTML Semantic Elements', 'url': 'https://www.w3schools.com/html/html5_semantic_elements.asp'},
        {'label': 'W3Schools - HTML Media', 'url': 'https://www.w3schools.com/html/html_media.asp'},
        {'label': 'W3Schools - CSS Introduction', 'url': 'https://www.w3schools.com/css/css_intro.asp'},
        {'label': 'W3Schools - CSS Syntax', 'url': 'https://www.w3schools.com/css/css_syntax.asp'},
        {'label': 'W3Schools - CSS Selectors', 'url': 'https://www.w3schools.com/css/css_selectors.asp'},
        {'label': 'W3Schools - CSS Colors', 'url': 'https://www.w3schools.com/css/css_colors.asp'},
        {'label': 'W3Schools - CSS Fonts', 'url': 'https://www.w3schools.com/css/css_font.asp'},
        {'label': 'W3Schools - CSS Box Model', 'url': 'https://www.w3schools.com/css/css_boxmodel.asp'},
        {'label': 'W3Schools - CSS Position', 'url': 'https://www.w3schools.com/css/css_position.asp'},
        {'label': 'W3Schools - CSS Flexbox', 'url': 'https://www.w3schools.com/css/css3_flexbox.asp'},
        {'label': 'W3Schools - CSS Grid', 'url': 'https://www.w3schools.com/css/css_grid.asp'},
        {'label': 'Python Tutorial - Whetting Your Appetite', 'url': 'https://docs.python.org/3/tutorial/appetite.html'},
        {'label': 'Python Tutorial - Using the Interpreter', 'url': 'https://docs.python.org/3/tutorial/interpreter.html'},
        {'label': 'Python Tutorial - An Informal Introduction', 'url': 'https://docs.python.org/3/tutorial/introduction.html'},
        {'label': 'Python Tutorial - Control Flow', 'url': 'https://docs.python.org/3/tutorial/controlflow.html'},
        {'label': 'Python Tutorial - Data Structures', 'url': 'https://docs.python.org/3/tutorial/datastructures.html'},
        {'label': 'Python Tutorial - Modules', 'url': 'https://docs.python.org/3/tutorial/modules.html'},
        {'label': 'Python Tutorial - Input and Output', 'url': 'https://docs.python.org/3/tutorial/inputoutput.html'},
        {'label': 'Python Tutorial - Errors and Exceptions', 'url': 'https://docs.python.org/3/tutorial/errors.html'},
        {'label': 'Python Tutorial - Classes', 'url': 'https://docs.python.org/3/tutorial/classes.html'},
        {'label': 'Python Tutorial - Standard Library', 'url': 'https://docs.python.org/3/tutorial/stdlib.html'},
        {'label': 'Python Tutorial - Standard Library II', 'url': 'https://docs.python.org/3/tutorial/stdlib2.html'},
        {'label': 'Python Tutorial - Virtual Environments', 'url': 'https://docs.python.org/3/tutorial/venv.html'},
        {'label': 'Python Tutorial - Floating Point Arithmetic', 'url': 'https://docs.python.org/3/tutorial/floatingpoint.html'},
        {'label': 'Python Library - Built-in Functions', 'url': 'https://docs.python.org/3/library/functions.html'},
        {'label': 'Python Library - Built-in Types', 'url': 'https://docs.python.org/3/library/stdtypes.html'},
        {'label': 'Python Library - Text Sequence Type (str)', 'url': 'https://docs.python.org/3/library/string.html'},
        {'label': 'Python Library - Regular Expressions', 'url': 'https://docs.python.org/3/library/re.html'},
        {'label': 'Python Library - datetime', 'url': 'https://docs.python.org/3/library/datetime.html'},
        {'label': 'Python Library - collections', 'url': 'https://docs.python.org/3/library/collections.html'},
        {'label': 'Python Library - json', 'url': 'https://docs.python.org/3/library/json.html'},
        {'label': 'Python Library - os', 'url': 'https://docs.python.org/3/library/os.html'},
        {'label': 'Python Library - pathlib', 'url': 'https://docs.python.org/3/library/pathlib.html'},
        {'label': 'Python Library - unittest', 'url': 'https://docs.python.org/3/library/unittest.html'},
        {'label': 'Python Library - logging', 'url': 'https://docs.python.org/3/library/logging.html'},
        {'label': 'Python Library - sqlite3', 'url': 'https://docs.python.org/3/library/sqlite3.html'},
        {'label': 'Python Library - typing', 'url': 'https://docs.python.org/3/library/typing.html'},
        {'label': 'Python Library - argparse', 'url': 'https://docs.python.org/3/library/argparse.html'},
        {'label': 'Python Library - random', 'url': 'https://docs.python.org/3/library/random.html'},
        {'label': 'MDN - JavaScript Guide: Introduction', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Introduction'},
        {'label': 'MDN - JavaScript Guide: Grammar and types', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Grammar_and_types'},
        {'label': 'MDN - JavaScript Guide: Control flow and error handling', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Control_flow_and_error_handling'},
        {'label': 'MDN - JavaScript Guide: Loops and iteration', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Loops_and_iteration'},
        {'label': 'MDN - JavaScript Guide: Functions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Functions'},
        {'label': 'MDN - JavaScript Guide: Expressions and Operators', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Expressions_and_Operators'},
        {'label': 'MDN - JavaScript Guide: Numbers and dates', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Numbers_and_dates'},
        {'label': 'MDN - JavaScript Guide: Text formatting', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Text_formatting'},
        {'label': 'MDN - JavaScript Guide: Regular expressions', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Regular_expressions'},
        {'label': 'MDN - JavaScript Guide: Indexed collections', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Indexed_collections'},
        {'label': 'MDN - JavaScript Guide: Keyed collections', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Keyed_collections'},
        {'label': 'MDN - JavaScript Guide: Working with objects', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Working_with_objects'},
        {'label': 'MDN - JavaScript Guide: Details of the Object Model', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Details_of_the_Object_Model'},
        {'label': 'MDN - JavaScript Guide: Using classes', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_classes'},
        {'label': 'MDN - JavaScript Guide: Iterators and generators', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Iterators_and_generators'},
        {'label': 'MDN - JavaScript Guide: Modules', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules'},
        {'label': 'MDN - JavaScript Guide: Using promises', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises'},
        {'label': 'MDN - JavaScript Guide: Meta programming', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Meta_programming'},
        {'label': 'MDN - Array', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array'},
        {'label': 'MDN - Array.prototype.map()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/map'},
        {'label': 'MDN - Array.prototype.filter()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/filter'},
        {'label': 'MDN - Array.prototype.reduce()', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/reduce'},
        {'label': 'MDN - Object', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object'},
        {'label': 'MDN - String', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String'},
        {'label': 'MDN - Number', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number'},
        {'label': 'MDN - Math', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math'},
        {'label': 'MDN - JSON', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON'},
        {'label': 'MDN - Promise', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise'},
        {'label': 'W3Schools - SQL Introduction', 'url': 'https://www.w3schools.com/sql/sql_intro.asp'},
        {'label': 'W3Schools - SQL Syntax', 'url': 'https://www.w3schools.com/sql/sql_syntax.asp'},
        {'label': 'W3Schools - SQL SELECT', 'url': 'https://www.w3schools.com/sql/sql_select.asp'},
        {'label': 'W3Schools - SQL DISTINCT', 'url': 'https://www.w3schools.com/sql/sql_distinct.asp'},
        {'label': 'W3Schools - SQL WHERE', 'url': 'https://www.w3schools.com/sql/sql_where.asp'},
        {'label': 'W3Schools - SQL AND, OR, NOT', 'url': 'https://www.w3schools.com/sql/sql_and_or.asp'},
        {'label': 'W3Schools - SQL ORDER BY', 'url': 'https://www.w3schools.com/sql/sql_orderby.asp'},
        {'label': 'W3Schools - SQL INSERT INTO', 'url': 'https://www.w3schools.com/sql/sql_insert.asp'},
        {'label': 'W3Schools - SQL UPDATE', 'url': 'https://www.w3schools.com/sql/sql_update.asp'},
        {'label': 'W3Schools - SQL DELETE', 'url': 'https://www.w3schools.com/sql/sql_delete.asp'},
        {'label': 'W3Schools - SQL TOP / LIMIT', 'url': 'https://www.w3schools.com/sql/sql_top.asp'},
        {'label': 'W3Schools - SQL MIN and MAX', 'url': 'https://www.w3schools.com/sql/sql_min_max.asp'},
        {'label': 'W3Schools - SQL COUNT, AVG, SUM', 'url': 'https://www.w3schools.com/sql/sql_count_avg_sum.asp'},
        {'label': 'W3Schools - SQL LIKE', 'url': 'https://www.w3schools.com/sql/sql_like.asp'},
        {'label': 'W3Schools - SQL Wildcards', 'url': 'https://www.w3schools.com/sql/sql_wildcards.asp'},
        {'label': 'W3Schools - SQL IN', 'url': 'https://www.w3schools.com/sql/sql_in.asp'},
        {'label': 'W3Schools - SQL BETWEEN', 'url': 'https://www.w3schools.com/sql/sql_between.asp'},
        {'label': 'W3Schools - SQL Aliases', 'url': 'https://www.w3schools.com/sql/sql_alias.asp'},
        {'label': 'W3Schools - SQL Joins', 'url': 'https://www.w3schools.com/sql/sql_join.asp'},
        {'label': 'W3Schools - SQL INNER JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_inner.asp'},
        {'label': 'W3Schools - SQL LEFT JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_left.asp'},
        {'label': 'W3Schools - SQL RIGHT JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_right.asp'},
        {'label': 'W3Schools - SQL FULL JOIN', 'url': 'https://www.w3schools.com/sql/sql_join_full.asp'},
        {'label': 'W3Schools - SQL UNION', 'url': 'https://www.w3schools.com/sql/sql_union.asp'},
        {'label': 'W3Schools - SQL GROUP BY', 'url': 'https://www.w3schools.com/sql/sql_groupby.asp'},
        {'label': 'W3Schools - SQL HAVING', 'url': 'https://www.w3schools.com/sql/sql_having.asp'},
        {'label': 'W3Schools - SQL EXISTS', 'url': 'https://www.w3schools.com/sql/sql_exists.asp'},
        {'label': 'W3Schools - SQL ANY and ALL', 'url': 'https://www.w3schools.com/sql/sql_any_all.asp'},
        {'label': 'W3Schools - SQL CASE', 'url': 'https://www.w3schools.com/sql/sql_case.asp'},
        {'label': 'W3Schools - SQL NULL Values', 'url': 'https://www.w3schools.com/sql/sql_isnull.asp'},
        {'label': 'pandas - Reshaping and pivot tables', 'url': 'https://pandas.pydata.org/docs/user_guide/reshaping.html'},
        {'label': 'pandas - 10 Minutes to pandas', 'url': 'https://pandas.pydata.org/docs/user_guide/10min.html'},
        {'label': 'pandas - Intro to Data Structures', 'url': 'https://pandas.pydata.org/docs/user_guide/dsintro.html'},
        {'label': 'pandas - DataFrame reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.html'},
        {'label': 'pandas - read_csv reference', 'url': 'https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html'},
        {'label': 'pandas - Group By: split-apply-combine', 'url': 'https://pandas.pydata.org/docs/user_guide/groupby.html'},
        {'label': 'pandas - Merge, join, concatenate', 'url': 'https://pandas.pydata.org/docs/user_guide/merging.html'},
        {'label': 'pandas - Visualization', 'url': 'https://pandas.pydata.org/docs/user_guide/visualization.html'},
        {'label': 'pandas - Working with missing data', 'url': 'https://pandas.pydata.org/docs/user_guide/missing_data.html'},
        {'label': 'pandas - IO tools', 'url': 'https://pandas.pydata.org/docs/user_guide/io.html'},
        {'label': 'NumPy - Absolute beginners guide', 'url': 'https://numpy.org/doc/stable/user/absolute_beginners.html'},
        {'label': 'NumPy - Quickstart tutorial', 'url': 'https://numpy.org/doc/stable/user/quickstart.html'},
        {'label': 'W3Schools - CSS Media Queries', 'url': 'https://www.w3schools.com/css/css3_mediaqueries.asp'},
        {'label': 'W3Schools - CSS Transitions', 'url': 'https://www.w3schools.com/css/css3_transitions.asp'},
        {'label': 'W3Schools - CSS Animations', 'url': 'https://www.w3schools.com/css/css3_animations.asp'},
        {'label': 'React - Render and Commit', 'url': 'https://react.dev/learn/render-and-commit'},
        {'label': 'React - Describing the UI', 'url': 'https://react.dev/learn/describing-the-ui'},
        {'label': 'React - Adding Interactivity', 'url': 'https://react.dev/learn/adding-interactivity'},
        {'label': 'React - Managing State', 'url': 'https://react.dev/learn/managing-state'},
        {'label': 'React - Thinking in React', 'url': 'https://react.dev/learn/thinking-in-react'},
        {'label': 'React - Reference', 'url': 'https://react.dev/reference/react'},
        {'label': 'Git - Getting a Git Repository', 'url': 'https://git-scm.com/book/en/v2/Git-Basics-Getting-a-Git-Repository'},
        {'label': 'Git - Pro Git book', 'url': 'https://git-scm.com/book/en/v2'},
        {'label': 'GitHub - Hello World quickstart', 'url': 'https://docs.github.com/en/get-started/quickstart/hello-world'},
        {'label': 'MDN - HTTP GET method', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods/GET'},
        {'label': 'MDN - Fetch API', 'url': 'https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API'},
        {'label': 'Python Library - math', 'url': 'https://docs.python.org/3/library/math.html'},
        {'label': 'Python HOWTO - Regular Expression HOWTO', 'url': 'https://docs.python.org/3/howto/regex.html'},
        {'label': 'Python HOWTO - Logging HOWTO', 'url': 'https://docs.python.org/3/howto/logging.html'},
        {'label': 'Python HOWTO - Argparse Tutorial', 'url': 'https://docs.python.org/3/howto/argparse.html'},
        {'label': 'Python HOWTO - Functional Programming', 'url': 'https://docs.python.org/3/howto/functional.html'},
        {'label': 'Python HOWTO - Sorting', 'url': 'https://docs.python.org/3/howto/sorting.html'},
        {'label': 'Python HOWTO - Descriptor Guide', 'url': 'https://docs.python.org/3/howto/descriptor.html'},
        {'label': 'MDN - Date', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date'},
        {'label': 'MDN - Map', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map'},
        {'label': 'MDN - Set', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Set'},
        {'label': 'MDN - Function', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Function'},
        {'label': 'MDN - Boolean', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Boolean'},
        {'label': 'MDN - Error', 'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error'},
        {'label': 'MDN - <p>: the Paragraph element', 'url': 'https://developer.mozilla.org/en-US/docs/Web/HTML/Element/p'},
    ],
}


# ---- topic-matched pool selection -------------------------------------------
# Pool links/videos used to rotate by day number alone, so a Git day could
# carry a React video (relabelled with the day's topic!) and MDN CSS links.
# Selection is now by keyword overlap with the DAY's topic: only entries
# that actually mention the topic are used, the real title is kept, and a
# topic with no matching pool entry gets none (Tavily live search fills
# real topic links when configured) — fewer related links beat wrong ones.
_POOL_STOPWORDS = {
    "what", "is", "are", "the", "a", "an", "and", "or", "of", "to", "for",
    "in", "on", "with", "your", "you", "introduction", "intro", "basics",
    "basic", "fundamentals", "overview", "getting", "started", "guide",
    "complete", "course", "learn", "learning", "become", "becoming",
    "foundations", "foundation", "core", "concepts", "tools", "setup",
    "hands", "practice", "intermediate", "skills", "skill", "real",
    "projects", "project", "advanced", "topics", "topic", "portfolio",
    "review", "deep", "dive", "best", "practices", "capstone", "final",
    "key", "terms", "worked", "examples", "example", "common", "mistakes",
    "avoid", "exercise", "world", "step", "drills", "mini", "recap",
    "techniques", "case", "study", "piece", "self", "test", "part",
    "developer", "engineer", "designer", "manager", "works", "refresh",
    "preparation", "human", "first", "build", "building", "using", "use",
    "how", "why", "when", "where", "from", "into", "about", "more", "full",
}
# Words too generic to prove a pool entry belongs on a non-pool roadmap:
# a Physician day mentioning "data" must not pull SQL links.
_POOL_GENERIC = {"data", "web", "online", "digital", "design", "development",
                 "management", "technology", "computer", "software",
                 "method", "methods", "system", "systems", "process",
                 "type", "types", "structure", "structures", "function",
                 "functions", "class", "classes", "object", "objects",
                 "event", "events", "form", "forms", "page", "pages",
                 "site", "app", "application", "service", "services",
                 "introduction", "tutorial", "tutorials", "lesson",
                 "lessons", "chapter", "unit", "module", "modules",
                 "user", "users", "customer", "customers", "people",
                 # "Component Building" (frontend) must not pull the
                 # Principal Component Analysis video (2026-12-25).
                 "component", "components"}


def _stem(word: str) -> str:
    w = (word or "").lower().strip(".")
    w = w.replace("isation", "ization").replace("ise", "ize")
    for suffix in ("ing", "edly", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def _topic_words(text: str) -> set:
    words = set()
    for w in re.findall(r"[a-z][a-z0-9+#.]*", (text or "").lower()):
        w = w.strip(".")
        if len(w) > 2 and w not in _POOL_STOPWORDS:
            words.add(_stem(w))
    return words


_TOPIC_SYNONYMS = {
    "dart": ("flutter",), "security": ("hacking", "ethical"),
    "seo": ("marketing",), "javascript": ("js",), "js": ("javascript",),
    "typescript": ("ts",), "kubernetes": ("k8s",),
    "visualisation": ("visualization",), "visualization": ("visualisation",),
    "cpp": ("c++",), "golang": ("go",),
}
_ENTRY_WORDS_CACHE = {}


def _ranked_pool(pool, topic: str, require_specific=True):
    """Pool entries that mention the topic, best overlap first. Only
    specific topic words count — a generic word ("data", "methods",
    "web") never proves an entry belongs on this day."""
    words = _topic_words(topic)
    if require_specific:
        words -= {_stem(w) for w in _POOL_GENERIC}
    # A few topic synonyms so a Dart day can use the Flutter pool video
    # and a Security day the ethical-hacking one.
    for word, synonyms in _TOPIC_SYNONYMS.items():
        if _stem(word) in words:
            words.update(_stem(w) for w in synonyms)
    if not words:
        return []
    ranked = []
    for i, entry in enumerate(pool):
        entry_words = _ENTRY_WORDS_CACHE.get(id(entry))
        if entry_words is None:
            text = " ".join(str(entry.get(k) or "")
                            for k in ("title", "label", "source", "url"))
            entry_words = {_stem(w) for w in
                           re.findall(r"[a-z][a-z0-9+#.]*", text.lower())}
            # URL slug filler (user_guide, docs, reference, ...) must
            # not count as a topic match.
            entry_words -= {"user", "guide", "docs", "doc", "org", "com",
                            "index", "reference", "api", "learn",
                            "tutorial", "introduction", "www", "watch",
                            "en", "us", "stable", "latest", "current"}
            _ENTRY_WORDS_CACHE[id(entry)] = entry_words
        score = len(words & entry_words)
        if score:
            ranked.append((score, i, entry))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked


def _ranked_all_pools(pools, topic: str, field):
    """Topic-matched entries from every pool (a Web Developer's
    JavaScript day needs the JavaScript pool, a Data day may need the
    Python pool), with the goal's own field preferred on ties. A
    Physician/Chef topic matches nothing and gets nothing."""
    ranked = []
    for key, pool in pools.items():
        if key == "default":
            continue
        bonus = 2 if key == field else 0
        ranked += [(score * 10 + bonus, i, entry)
                   for score, i, entry in _ranked_pool(pool, topic)]
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked


def _pick_ranked(ranked, count, absolute_day, used=None):
    """Pick `count` entries, rotating within the best-scoring group by
    day so neighbouring days on the same topic do not all get the same
    video/link."""
    if not ranked:
        return []
    best_score = ranked[0][0]
    best = [e for score, _, e in ranked if score == best_score]
    rest = [e for score, _, e in ranked if score != best_score]
    start = (max(1, absolute_day) - 1) % len(best)
    ordered = best[start:] + best[:start] + rest
    picked, seen = [], set(used or ())
    for entry in ordered:
        url = entry.get("url")
        if url in seen:
            continue
        seen.add(url)
        picked.append(entry)
        if len(picked) >= count:
            break
    if used is not None:
        used.update(e.get("url") for e in picked)
    return picked


def links_for_day(goal: str, absolute_day: int, topic: str = "", used=None) -> list:
    """The reading links for one day, matched to the day's topic.
    Returns fresh copies; [] when no pool entry is actually about the
    topic (never another field's links)."""
    import copy
    field = _field_key(goal)
    if not topic:
        if field is None:
            return []
        pool = _FIELD_LINK_POOLS[field]
        start = (2 * (absolute_day - 1)) % len(pool)
        return [copy.deepcopy(pool[start]),
                copy.deepcopy(pool[(start + 1) % len(pool)])]
    ranked = _ranked_all_pools(_FIELD_LINK_POOLS, topic, field)
    return [copy.deepcopy(e) for e in _pick_ranked(ranked, 2, absolute_day, used)]

_FIELD_KEYWORDS = {
    "web": ("web", "html", "css", "frontend", "full stack", "full-stack"),
    "python": ("python", "django", "flask", "fastapi"),
    "javascript": ("javascript", "node", "react", "next.js", "typescript"),
    "data": ("data", "sql", "excel", "statistics"),
}


def _field_key(goal: str):
    """The curated-pool field for a goal, or None when the goal is in
    no known field. None used to fall through to a "default" pool that
    was really the web pool — a Physician roadmap came back with HTML
    videos and MDN/Python links. Unknown fields now get no pool
    links/video at all; Tavily live search fills real topic links
    when configured."""
    for key, keywords in _FIELD_KEYWORDS.items():
        if _keyword_hit(goal, keywords):
            return key
    return None


def video_for_day(goal: str, absolute_day: int, topic: str = "", used=None) -> dict:
    """The video for one day, matched to the day's topic, with its REAL
    title (never relabelled with the day's topic). Returns a fresh copy,
    or None when no pool video is actually about the topic."""
    import copy
    field = _field_key(goal)
    if not topic:
        if field is None:
            return None
        pool = _FIELD_VIDEO_POOLS[field]
        return copy.deepcopy(pool[(absolute_day - 1) % len(pool)])
    ranked = _ranked_all_pools(_FIELD_VIDEO_POOLS, topic, field)
    picked = _pick_ranked(ranked, 1, absolute_day, used)
    return copy.deepcopy(picked[0]) if picked else None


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


_TOPIC_STOPWORDS = {
    "what", "is", "are", "the", "a", "an", "and", "or", "of", "to", "for",
    "in", "on", "with", "your", "you", "introduction", "intro", "basics",
    "basic", "fundamentals", "overview", "getting", "started", "guide",
    "complete", "course", "learn", "become", "becoming",
    "foundations", "foundation", "core", "concepts", "tools", "setup",
    "hands-on", "practice", "intermediate", "real",
    "advanced", "topics", "best", "practices", "as", "by", "into",
    # Role/generic words are not a topic: "Machine Learning Engineer"
    # is about machine learning, "How the Web Works" about the web —
    # the old longest-word pick produced "Engineer fundamentals" and
    # "Works fundamentals" day titles.
    "developer", "engineer", "designer", "manager", "analyst",
    "scientist", "works", "refresh", "preparation", "human", "first",
    "using", "connecting", "modern", "essential", "essentials",
    "how", "why", "when", "where",
}


def _distinctive_words(name: str):
    return [w for w in re.findall(r"[A-Za-z][A-Za-z0-9+#./]*", name or "")
            if w.lower().strip(".") not in _TOPIC_STOPWORDS
            and len(w.strip(".")) > 1]


def topic_phrase(name: str) -> str:
    """The topic phrase of a module/week name: its first two distinctive
    words, used to name a day's own topic WITHOUT repeating the whole
    week heading inside the day title ("What is HTML" -> "HTML",
    "Knife Skills and Safety" -> "Knife Skills", "Machine Learning
    Basics" -> "Machine Learning"). When the phrase would BE the whole
    heading ("Machine Learning" week), only the first word is used so
    the day title never contains the week heading."""
    words = _distinctive_words(name)
    if not words:
        words = re.findall(r"[A-Za-z][A-Za-z0-9+#.]*", name or "") or ["Topic"]
    # Two-word topic headings stay whole ("Data Cleaning" days are
    # "Data Cleaning fundamentals", never just "Data fundamentals");
    # the full week heading with its qualifiers ("Data Cleaning
    # Basics", "What is HTML") is still never repeated in a day title.
    phrase_words = words[:2]
    out = []
    for w in phrase_words:
        w = w.strip(".")
        out.append(w if w.isupper() or "/" in w
                   else w[0].upper() + w[1:])
    return " ".join(out)


def topic_keyword(name: str) -> str:
    """Back-compat single-word form of topic_phrase."""
    return topic_phrase(name).split()[0]


# A day's own topic, phrased around the module topic phrase only.
_DAY_TOPIC_PATTERNS = [
    "{k} fundamentals", "Key terms in {k}", "{k} in practice",
    "Worked examples in {k}", "Common {kl} mistakes to avoid",
    "Hands-on {kl} exercise", "Real-world {kl} examples",
    "{k} step by step", "{k} practice drills", "{k} mini project",
    "{k} review and recap", "Advanced {kl} techniques",
    "{k} case study", "{k} portfolio piece", "{k} self-test",
]


def _lower_phrase(phrase: str) -> str:
    words = phrase.split()
    # Keep acronyms/brands intact: JavaScript, APIs, HTML — never
    # "javaScript" / "aPIs" in a day title.
    return " ".join(
        w if (w.isupper() or any(c.isupper() for c in w[1:]))
        else w[0].lower() + w[1:] for w in words)


def day_topic_title(module_name: str, index: int) -> str:
    k = topic_phrase(module_name)
    pat = _DAY_TOPIC_PATTERNS[index % len(_DAY_TOPIC_PATTERNS)]
    cycle = index // len(_DAY_TOPIC_PATTERNS)
    title = pat.format(k=k, kl=_lower_phrase(k))
    if cycle:
        title += f" (part {cycle + 1})"
    return title


def clean_day_title(title: str, week_title: str, index: int = 0) -> str:
    """A day title must be that day's own topic only — never the week
    heading repeated inside it, at the start, middle or end
    ("What is HTML: core concepts", "Core concepts — What is HTML").
    Keeps the day's own remainder when there is one."""
    t = re.sub(r"\s+", " ", (title or "").strip())
    wt = re.sub(r"\s+", " ", (week_title or "").strip())
    if not t:
        return day_topic_title(wt, index) if wt else "Practice"
    # A single-word week heading inside a day title is just the topic
    # word ("Common joins mistakes to avoid" in a Joins week) — only a
    # repeated multi-word heading, an exact copy, or a heading prefix
    # with a separator is the old repetition bug.
    repeated = bool(wt) and (
        t.lower() == wt.lower()
        or re.match(re.escape(wt) + r"\s*[:—\-–|,]", t, re.I)
        or (len(wt.split()) >= 2 and wt.lower() in t.lower()))
    if repeated:
        rest = re.sub(re.escape(wt), "", t, flags=re.I)
        rest = rest.strip(" :—-–|,.").strip()
        rest = re.sub(r"\s+", " ", rest)
        # A generic remainder ("Key terms in", "Step by step",
        # "In practice") is a broken fragment, not a day topic —
        # the original title naming the topic is the proper day
        # title (verified on a model Chef roadmap 2026-12-25:
        # "Key terms in Knife Skills" became "Key terms in").
        generic_rest = rest.lower() in (
            "core concepts", "key ideas", "fundamentals", "basics",
            "introduction", "overview", "step by step",
            "practice drills", "mini project", "review and recap",
            "advanced techniques", "case study", "portfolio piece",
            "in practice", "worked examples in", "key terms in",
            "common mistakes to avoid", "hands-on exercise",
            "real-world examples", "drills", "self-test")
        dangling = rest.lower().rsplit(" ", 1)[-1] in (
            "in", "of", "for", "to", "with", "on") if rest else True
        if generic_rest or dangling:
            # Heading prefix with a separator ("What is HTML: core
            # concepts") is the repetition bug; a plain topic mention
            # ("Key terms in Knife Skills") is a proper day title.
            if t.lower() == wt.lower() or re.match(
                    re.escape(wt) + r"\s*[:—\-–|,]", t, re.I) or re.search(
                    r"[:—\-–|,]\s*" + re.escape(wt) + r"$", t, re.I):
                return day_topic_title(wt, index)
            return t
        if len(rest) >= 3:
            return rest[0].upper() + rest[1:]
        return day_topic_title(wt, index)
    return t


_GENERIC_WEEK_WORDS = ("foundations", "core concepts", "tools & setup",
                       "hands-on practice", "intermediate skills",
                       "real projects", "advanced topics",
                       "portfolio & review", "deep dive", "best practices",
                       "capstone project", "final review")


def _is_generic_week_topic(goal: str, week_topic: str) -> bool:
    """Template/customise week headings ("Web Developer foundations",
    "Data Analyst deep dive") name a phase, not a topic — the field
    progression supplies the specific day topics for those."""
    wt = (week_topic or "").strip().lower()
    goal_l = (goal or "").strip().lower()
    if goal_l and wt.startswith(goal_l) and any(
            wt.endswith(w) for w in _GENERIC_WEEK_WORDS):
        return True
    goal_words = {w.lower() for w in _distinctive_words(goal or "")}
    week_words = {w.lower() for w in _distinctive_words(week_topic or "")}
    return bool(week_words) and week_words == goal_words


def day_topic_for(goal: str, absolute_day: int, week_topic: str) -> str:
    """The specific heading for one day.

    Known fields have a hand-written progression, but it is only used
    when it actually belongs to this week: it used to run by absolute
    day alone, so a Data Scientist "Machine Learning Basics" week had
    Excel days and a Frontend "JavaScript Basics" week had Git days.
    When the progression does not match the week heading, the day
    title is built from the week topic itself — always related."""
    topics = _FIELD_DAY_TOPICS.get(_field_key(goal))
    day_of_week = (absolute_day - 1) % 7
    if topics:
        idx = absolute_day - 1
        if _is_generic_week_topic(goal, week_topic):
            use_progression = True
        else:
            week_start = idx - day_of_week
            block = [topics[(week_start + i) % len(topics)]
                     for i in range(7)]
            week_words = {_stem(w) for w in _topic_words(week_topic)}
            goal_words = {_stem(w) for w in _topic_words(goal)}
            shared = []
            for title in block:
                shared += list(week_words & _topic_words(title))
            # Aligned when the week's own (non-goal) topic shows up in
            # the progression block, or it shows up repeatedly.
            use_progression = bool(
                [w for w in shared if w not in goal_words]
                or len(shared) >= 3)
        if use_progression:
            if idx < len(topics):
                return topics[idx]
            cycle = idx // len(topics)
            base = topics[idx % len(topics)]
            suffix = {1: " — advanced", 2: " — in depth",
                      3: " — mastery"}.get(cycle, f" — part {cycle + 1}")
            return f"{base}{suffix}"
        return day_topic_title(week_topic, day_of_week)
    # Unknown field: the day's own topic around the week topic phrase.
    # Generic template weeks repeat the same phrase every week, so the
    # angle shifts with the absolute day to stay unique; a specific
    # week topic restarts the angles each week (no "(part 2)" on the
    # first day of a brand-new topic).
    index = (absolute_day - 1 if _is_generic_week_topic(goal, week_topic)
             else day_of_week)
    return day_topic_title(week_topic, index)


def distinct_day(goal: str, week_topic: str, week_no: int, absolute_day: int,
                 resource: dict, used=None) -> dict:
    """Build one complete, distinct day: a unique topic-specific heading,
    learn points, a video matching the day's topic (real title kept),
    reading links matched to the topic, and an assignment for that day."""
    topic = day_topic_for(goal, absolute_day, week_topic)
    # A generic phase heading ("Data Science tools & setup") must not
    # pollute topic matching; a specific week topic helps it.
    context = (topic if _is_generic_week_topic(goal, week_topic)
               else f"{topic} {week_topic}")
    return {
        "day": absolute_day,
        "title": topic,
        "learn": [f"{topic} — what it is and why it matters",
                  f"{topic} — how it works in practice"],
        "video": video_for_day(goal, absolute_day, context, used),
        "links": links_for_day(goal, absolute_day, context, used),
        "assignment": f"Practise {topic}: build a small example and save your work.",
        "detail": True,
    }

def _weeks_from_duration(duration):
    # Shared parser: words/Roman Urdu/days too; 8 only when unstated.
    from .duration import weeks_from_duration
    return weeks_from_duration(duration)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "roadmap"


# Related week outlines for common categories with no library roadmap and
# no pool field. Template fallback only (clearly labelled, model builds
# first when available) — but a Physician starter outline must still be
# about medicine and a Chef one about cooking, never "Physician core
# concepts / tools & setup" generic phases.
_TEMPLATE_WEEK_TOPICS = [
    (("physician", "doctor", "mbbs", "medical officer"), [
        "Human Anatomy", "Human Physiology", "Biochemistry Basics",
        "Pathology Basics", "Pharmacology Basics",
        "Patient Assessment and Diagnosis", "Clinical Examination Skills",
        "Internal Medicine Basics", "Medical Ethics and Communication",
        "Emergency Care Basics", "Clinical Case Practice",
        "Medical Career and Licensing"]),
    (("chef", "cook", "culinary"), [
        "Kitchen Safety and Hygiene", "Knife Skills",
        "Ingredients and Seasoning", "Cooking Methods and Heat",
        "Stocks Soups and Sauces", "Vegetables and Grains",
        "Meat Poultry and Seafood", "Baking and Desserts",
        "Menu Planning and Costing", "Plating and Presentation",
        "Kitchen Management", "Chef Portfolio and Career"]),
    (("nurse", "nursing"), [
        "Human Anatomy for Nurses", "Patient Care Basics",
        "Vital Signs and Assessment", "Infection Control and Hygiene",
        "Medication Administration", "Wound Care Basics",
        "Medical Surgical Nursing", "Emergency Nursing Basics",
        "Patient Communication", "Clinical Practice Skills",
        "Nursing Ethics and Law", "Nursing Career and Licensing"]),
    (("teacher", "teaching"), [
        "Teaching Foundations", "Child Psychology Basics",
        "Lesson Planning", "Classroom Management",
        "Teaching Methods and Activities", "Assessment and Feedback",
        "Inclusive Education", "Educational Technology",
        "Subject Teaching Practice", "Parent Communication",
        "Teacher Portfolio", "Teaching Career and Interviews"]),
    (("lawyer", "advocate", "attorney"), [
        "Legal System Basics", "Constitutional Law Basics",
        "Contract Law", "Criminal Law Basics", "Civil Law and Procedure",
        "Legal Research and Writing", "Evidence Law Basics",
        "Courtroom Skills", "Client Interviewing",
        "Legal Ethics", "Case Practice", "Law Career and Licensing"]),
    (("electrician", "electrical technician"), [
        "Electrical Safety", "Voltage Current and Resistance",
        "Electrical Tools and Wiring", "Circuits and Load Calculation",
        "Switches Sockets and Lighting", "Motors and Generators",
        "Earthing and Protection", "Fault Finding and Repair",
        "House Wiring Practice", "Industrial Electrical Basics",
        "Electrical Codes and Standards", "Electrician Career"]),
    (("wedding planner", "event planner"), [
        "Wedding Planning Basics", "Client Consultation and Budget",
        "Venue Selection", "Vendors and Contracts",
        "Wedding Design and Decor", "Catering and Menu Planning",
        "Timeline and Coordination", "Guest Management",
        "Photography and Entertainment", "Wedding Day Management",
        "Wedding Business Marketing", "Planner Portfolio"]),
    (("drone pilot", "drone operator"), [
        "Drone Types and Parts", "Flight Safety and Regulations",
        "Drone Controls and Takeoff", "Camera Settings for Drones",
        "Aerial Photography Basics", "Aerial Videography Basics",
        "Flight Planning and Weather", "Drone Maintenance and Batteries",
        "Mapping and Survey Basics", "Client Work and Pricing",
        "Drone Portfolio", "Drone Pilot Career"]),
    (("pharmacist", "pharmacy"), [
        "Pharmacy Foundations", "Human Physiology for Pharmacy",
        "Pharmacology Basics", "Drug Dosage Calculation",
        "Prescription Reading", "Medicine Storage and Safety",
        "Patient Counselling", "Pharmacy Law and Ethics",
        "Clinical Pharmacy Basics", "Pharmacy Management",
        "Case Practice", "Pharmacist Career and Licensing"]),
    (("accountant", "accounting"), [
        "Accounting Foundations", "Bookkeeping Basics",
        "Financial Statements", "Excel for Accounting",
        "Taxation Basics", "Payroll Basics", "Auditing Basics",
        "Cost Accounting", "Accounting Software Practice",
        "Business Finance Basics", "Case Practice",
        "Accountant Career and Certification"]),
]


def _template_week_topics(goal, goal_title):
    g = (goal or "").lower()
    for keywords, topics in _TEMPLATE_WEEK_TOPICS:
        if _keyword_hit(g, keywords):
            return list(topics)
    return [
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


def build_template_roadmap(goal, level="Beginner", duration="2 months"):
    """Generic, clearly-labelled template roadmap for a goal with no library
    match and no LLM key. EVERY day is complete: what to learn, a video,
    reading links and an assignment — never just a title."""
    weeks_n = _weeks_from_duration(duration)
    goal_title = (goal or "General").strip().title()
    res = resource_for_goal(goal)
    topics = _template_week_topics(goal, goal_title)
    months = []
    day = 0
    used_urls = set()
    seen_titles = {}
    for wi in range(weeks_n):
        topic = topics[wi % len(topics)]
        days = []
        for di in range(7):
            day += 1
            # Every day gets its OWN specific heading, material, video and
            # assignment from distinct_day — no repeated 7-day pattern, and
            # no single video shared by every day.
            days.append(distinct_day(goal, topic, wi + 1, day, res, used_urls))
        week = {"week": wi + 1, "title": topic, "days": days}
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(week)
    for m in months:
        for w in m["weeks"]:
            for d in w["days"]:
                n = seen_titles.get(d["title"].lower(), 0) + 1
                seen_titles[d["title"].lower()] = n
                if n > 1:
                    d["title"] = f"{d['title']} (part {n})"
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
