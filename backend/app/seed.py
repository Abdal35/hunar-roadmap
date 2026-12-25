"""Seed library: 34 pre-built roadmaps with real outlines grounded in the
standard learning path for each field.

Week 1 of Web Developer matches the approved design exactly. EVERY day of
every roadmap is complete: what to learn, a video (title + URL), reading
links and an assignment — never just a title. seed_library() inserts any
missing roadmaps and upgrades the existing system-seeded ones to the
complete content, so an existing database gains the new roadmaps and the
full day content on startup.
"""
import copy

from .db import connect, jdumps, now_iso
from .groq import distinct_day, links_for_day, resource_for_goal, video_for_day

def _week_days(goal, topic, week_no, start_day, resource, detailed_days=None,
               used=None):
    """Every day is complete AND distinct: a unique topic-specific heading,
    learn points, a video matching that day's topic, reading links and an
    assignment — never the same 7 headings or the same video repeated every
    week. detailed_days: optional dict {day_offset(0-6): full day dict}
    overriding; any video/links it leaves out are filled with a distinct
    rotating video and the roadmap's links."""
    days = []
    for i in range(7):
        if detailed_days and i in detailed_days:
            d = copy.deepcopy(detailed_days[i])
            d["day"] = start_day + i
            context = f"{d.get('title', topic)} {topic}"
            if not d.get("video"):
                # Topic-matched pool video, real title kept.
                d["video"] = video_for_day(goal, start_day + i, context, used)
            elif used is not None and d["video"].get("url"):
                used.add(d["video"]["url"])
            if not d.get("links"):
                d["links"] = links_for_day(goal, start_day + i, context, used)
            elif used is not None:
                used.update(l.get("url") for l in d["links"])
            if not d.get("learn"):
                d["learn"] = [f"{d.get('title', topic)} — key ideas"]
            if not d.get("assignment"):
                d["assignment"] = f"Practise {d.get('title', topic)} and save your work."
            d["detail"] = True
            days.append(d)
            continue
        days.append(distinct_day(goal, topic, week_no, start_day + i, resource, used))
    return days


def build_roadmap(slug, title, goal, level, duration, week_titles, detailed_week1=None):
    resource = resource_for_goal(goal or title)
    months = []
    day = 0
    used_urls = set()  # no video/link repeats anywhere in the roadmap
    for wi, wt in enumerate(week_titles):
        days = _week_days(goal, wt, wi + 1, day + 1, resource,
                          detailed_days=detailed_week1 if wi == 0 else None,
                          used=used_urls)
        day += 7
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append({"week": wi + 1, "title": wt, "days": days})
    seen_titles = {}
    for m in months:
        for w in m["weeks"]:
            for d in w["days"]:
                n = seen_titles.get(d["title"].lower(), 0) + 1
                seen_titles[d["title"].lower()] = n
                if n > 1:
                    d["title"] = f"{d['title']} (part {n})"
    return {
        "slug": slug, "title": title, "goal": goal, "level": level,
        "duration": duration, "total_days": len(week_titles) * 7,
        "template": False, "months": months,
    }


# --- Web Developer week 1, exactly as approved in the design -------------
WEB_DEV_WEEK1 = {
    0: {"day": 1, "title": "What is HTML?",
        "learn": ["What HTML is and what it does", "How web pages are structured",
                  "Your first HTML file"],
        "video": {"title": "HTML Crash Course For Absolute Beginners", "source": "Traversy Media",
                  "duration": "~1 hr", "url": "https://www.youtube.com/watch?v=UB1O30fR-EE"},
        "links": [{"label": "MDN — Introduction to HTML",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/Guide/HTML/Introduction"},
                  {"label": "W3Schools — HTML Attributes",
                   "url": "https://www.w3schools.com/html/html_attributes.asp"}],
        "assignment": "Create your first HTML file with a heading and a paragraph.",
        "detail": True},
    1: {"day": 2, "title": "HTML tags & elements",
        "learn": ["Headings, paragraphs, links & images",
                  "Lists — ordered & unordered",
                  "Semantic tags — header, nav, main, footer"],
        "video": {"title": "HTML Full Course - Build a Website Tutorial", "source": "freeCodeCamp.org",
                  "duration": "~2 hrs", "url": "https://www.youtube.com/watch?v=pQN-pnXPaVg"},
        "links": [{"label": "MDN — Heading elements",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/heading_elements"},
                  {"label": "W3Schools — HTML Comments",
                   "url": "https://www.w3schools.com/html/html_comments.asp"}],
        "assignment": "Build a simple page with a heading, a paragraph, an image and a link.",
        "detail": True},
    2: {"day": 3, "title": "Forms & inputs",
        "learn": ["Form tags — form, input, label", "Input types — text, email, password",
                  "Buttons and submitting a form"],
        "video": {"title": "Learn HTML - Full Tutorial for Beginners", "source": "freeCodeCamp.org",
                  "duration": "~2 hrs", "url": "https://www.youtube.com/watch?v=kUMe1FH4CHE"},
        "links": [{"label": "MDN — <label>: the Label element",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/label"},
                  {"label": "W3Schools — HTML Form Attributes",
                   "url": "https://www.w3schools.com/html/html_form_attributes.asp"}],
        "assignment": "Build a contact form with name, email and message fields.",
        "detail": True},
    3: {"day": 4, "title": "Build your first page",
        "learn": ["Putting tags together", "Structuring a full page",
                  "Checking your page in the browser"],
        "video": None,
        "links": [{"label": "MDN — <html>: the HTML Document element",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/html"},
                  {"label": "W3Schools — HTML Block and Inline Elements",
                   "url": "https://www.w3schools.com/html/html_blocks.asp"}],
        "assignment": "Build a complete personal profile page using everything from this week.",
        "detail": True},
    4: {"day": 5, "title": "HTML tables & media",
        "learn": ["Tables — rows, columns, headers", "Images, audio and video",
                  "Alt text and accessibility basics"],
        "video": None,
        "links": [{"label": "MDN — <tr>: the Table Row element",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/tr"},
                  {"label": "MDN — <audio>: the Embed Audio element",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/audio"}],
        "assignment": "Add a table and an image gallery to your profile page.",
        "detail": True},
    5: {"day": 6, "title": "Semantic HTML in depth",
        "learn": ["Why semantic tags matter", "header, nav, main, section, article, footer",
                  "Accessibility and SEO basics"],
        "video": None,
        "links": [{"label": "MDN — Document and website structure",
                   "url": "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Structuring_content/Document_and_website_structure"},
                  {"label": "W3Schools — HTML5 New Elements",
                   "url": "https://www.w3schools.com/html/html5_new_elements.asp"}],
        "assignment": "Rewrite your profile page using only semantic tags.",
        "detail": True},
    6: {"day": 7, "title": "Week 1 review & mini project",
        "learn": ["What you learned this week", "What is still unclear"],
        "video": None,
        "links": [{"label": "W3Schools — HTML Exercises",
                   "url": "https://www.w3schools.com/html/html_exercises.asp"},
                  {"label": "freeCodeCamp — Responsive Web Design",
                   "url": "https://www.freecodecamp.org/learn/responsive-web-design/"}],
        "assignment": "Build a small multi-section page from scratch and review the whole week.",
        "detail": True},
}

SPECS = [
    ("web-developer", "Web Developer", "Web Developer", "Beginner", "2 months",
     ["HTML Basics", "CSS Basics", "CSS Layout & Responsive Design", "Git, GitHub & Deployment",
      "JavaScript Basics", "JavaScript in the Browser (DOM)", "APIs & Fetch",
      "Final Project & Portfolio"], WEB_DEV_WEEK1),
    ("frontend-developer", "Frontend Developer", "Frontend Developer", "Beginner", "2 months",
     ["HTML Basics", "CSS Basics", "CSS Layout & Responsive Design", "JavaScript Basics",
      "DOM & Events", "React Basics", "React Projects", "Portfolio & Deployment"], None),
    ("backend-developer", "Backend Developer", "Backend Developer", "Beginner", "2 months",
     ["How the Web Works", "Python Basics", "Python for the Web", "Databases & SQL",
      "APIs with FastAPI", "Authentication & Security", "Testing & Deployment",
      "Final Project"], None),
    ("full-stack-developer", "Full Stack Developer", "Full Stack Developer", "Beginner", "3 months",
     ["HTML Basics", "CSS Basics", "JavaScript Basics", "React Basics",
      "Python Basics", "APIs with FastAPI", "Databases & SQL", "Authentication",
      "Connecting Frontend & Backend", "Testing", "Deployment", "Capstone Project"], None),
    ("python", "Python", "Python", "Beginner", "2 months",
     ["Python Setup & Basics", "Variables & Data Types", "Control Flow",
      "Functions & Modules", "Data Structures", "Files & Errors",
      "Object-Oriented Python", "Python Projects"], None),
    ("javascript", "JavaScript", "JavaScript", "Beginner", "2 months",
     ["JavaScript Basics", "Variables & Functions", "Arrays & Objects",
      "DOM Manipulation", "Events & Forms", "Fetch & APIs",
      "Modern JavaScript (ES6+)", "JavaScript Projects"], None),
    ("data-analyst", "Data Analyst", "Data Analyst", "Beginner", "2 months",
     ["Data Analysis Basics", "Excel for Analysis", "SQL Basics", "SQL for Analysis",
      "Python for Data", "Data Visualisation", "Dashboards & Reporting",
      "Portfolio Project"], None),
    ("data-scientist", "Data Scientist", "Data Scientist", "Intermediate", "3 months",
     ["Python for Data Science", "Statistics Basics", "Data Cleaning",
      "Exploratory Data Analysis", "Data Visualisation", "Machine Learning Basics",
      "Model Building", "Model Evaluation", "Deep Learning Intro",
      "NLP Basics", "Capstone Project", "Portfolio & Interviews"], None),
    ("machine-learning", "Machine Learning", "Machine Learning", "Intermediate", "3 months",
     ["Python & Math Refresh", "Data Preparation", "Supervised Learning",
      "Regression & Classification", "Unsupervised Learning", "Model Evaluation",
      "Feature Engineering", "Ensemble Methods", "Neural Networks",
      "Deep Learning", "ML Projects", "Deployment & Portfolio"], None),
    ("ai-engineer", "AI Engineer", "AI Engineer", "Intermediate", "3 months",
     ["Python & AI Basics", "Machine Learning Foundations", "Deep Learning",
      "Natural Language Processing", "Large Language Models", "Prompt Engineering",
      "Building with LLM APIs", "RAG & Vector Databases", "AI Agents",
      "Fine-Tuning Basics", "AI Projects", "Deployment & Portfolio"], None),
    ("devops", "DevOps", "DevOps", "Intermediate", "3 months",
     ["Linux & Command Line", "Networking Basics", "Git & Version Control",
      "Docker Basics", "Docker in Practice", "CI/CD Pipelines",
      "Cloud Basics (AWS)", "Infrastructure as Code", "Kubernetes Basics",
      "Monitoring & Logging", "DevOps Projects", "Final Review"], None),
    ("aws-cloud", "AWS / Cloud", "AWS / Cloud", "Beginner", "2 months",
     ["Cloud Concepts", "AWS Account & IAM", "EC2 & Compute", "S3 Storage",
      "Databases on AWS", "Networking (VPC)", "Lambda & Serverless",
      "Cloud Projects & Certification Prep"], None),
    ("cyber-security", "Cyber Security", "Cyber Security", "Beginner", "3 months",
     ["Security Fundamentals", "Networking for Security", "Linux for Security",
      "Web Security Basics", "Common Attacks (OWASP)", "Cryptography Basics",
      "Security Tools", "Incident Response", "Ethical Hacking Basics",
      "Cloud Security", "Security Projects", "Certification Prep"], None),
    ("flutter", "Flutter", "Flutter", "Beginner", "2 months",
     ["Dart Basics", "Flutter Setup & Widgets", "Layouts & Styling",
      "Navigation & Routing", "State Management", "Working with APIs",
      "Firebase Basics", "Flutter App Project"], None),
    ("react-native", "React Native", "React Native", "Beginner", "2 months",
     ["JavaScript Refresh", "React Native Setup", "Core Components",
      "Navigation", "State Management", "APIs & Data",
      "Native Features", "App Project & Publishing"], None),
    ("ui-ux-designer", "UI/UX Designer", "UI/UX Designer", "Beginner", "2 months",
     ["Design Thinking Basics", "User Research", "Wireframing",
      "Figma Basics", "Visual Design & Colour", "Typography",
      "Prototyping", "Design Portfolio Project"], None),
    ("digital-marketing", "Digital Marketing", "Digital Marketing", "Beginner", "2 months",
     ["Marketing Fundamentals", "Content Marketing", "SEO Basics",
      "Social Media Marketing", "Email Marketing", "Paid Ads Basics",
      "Analytics & Measurement", "Marketing Campaign Project"], None),
    ("sql", "SQL", "SQL", "Beginner", "1 month",
     ["SQL Basics", "Filtering & Sorting", "Joins", "Aggregations & Reporting"], None),
    ("java", "Java", "Java", "Beginner", "2 months",
     ["Java Setup & Basics", "Variables & Data Types", "Control Flow",
      "Object-Oriented Java", "Collections", "Exception Handling",
      "Java Projects", "Java & Databases"], None),
    ("cpp", "C++", "C++", "Beginner", "2 months",
     ["C++ Setup & Basics", "Variables & Operators", "Control Flow",
      "Functions", "Arrays & Pointers", "Object-Oriented C++",
      "STL Basics", "C++ Projects"], None),
    ("react", "React", "React", "Beginner", "1 month",
     ["React Basics", "Components & Props", "State & Events", "React Projects"], None),
    ("nodejs", "Node.js", "Node.js", "Beginner", "2 months",
     ["JavaScript for Node", "Node.js Basics", "Modules & npm",
      "Express Basics", "REST APIs", "Databases with Node",
      "Authentication", "Node.js Project"], None),
    ("graphic-design", "Graphic Design", "Graphic Design", "Beginner", "2 months",
     ["Design Basics", "Colour & Typography", "Photoshop Basics",
      "Illustrator Basics", "Logo Design", "Poster & Social Media Design",
      "Branding Basics", "Design Portfolio Project"], None),
    ("video-editing", "Video Editing", "Video Editing", "Beginner", "2 months",
     ["Video Editing Basics", "Editing Tools & Setup", "Cuts, Transitions & Effects",
      "Colour Correction", "Audio & Sound", "Motion Graphics Basics",
      "YouTube Video Project", "Editing Portfolio"], None),
    ("content-writing", "Content Writing", "Content Writing", "Beginner", "1 month",
     ["Writing Basics", "Blog Writing", "Copywriting", "SEO Writing & Portfolio"], None),
    ("seo", "SEO", "SEO", "Beginner", "2 months",
     ["SEO Fundamentals", "Keyword Research", "On-Page SEO", "Technical SEO",
      "Link Building", "Local SEO", "SEO Tools & Analytics", "SEO Project"], None),
    ("blockchain", "Blockchain", "Blockchain", "Intermediate", "3 months",
     ["Blockchain Basics", "How Crypto Works", "Solidity Basics", "Smart Contracts",
      "Ethereum & Web3", "dApps", "DeFi Basics", "Security & Audits",
      "Blockchain Projects", "Testing & Deployment", "Portfolio", "Final Review"], None),
    ("wordpress", "WordPress", "WordPress", "Beginner", "1 month",
     ["WordPress Basics", "Themes & Customisation", "Plugins & Pages",
      "WordPress Website Project"], None),
    ("android", "Android Development", "Android Development", "Beginner", "3 months",
     ["Kotlin Basics", "Android Studio Setup", "Layouts & UI",
      "Activities & Navigation", "Data & APIs", "Room Database", "Firebase",
      "Material Design", "Testing", "Publishing to Play Store",
      "Android App Project", "Final Review"], None),
    ("ios", "iOS Development", "iOS Development", "Beginner", "3 months",
     ["Swift Basics", "Xcode Setup", "SwiftUI Basics", "Layouts & Views",
      "Navigation", "Data & APIs", "Core Data", "App Design", "Testing",
      "App Store Publishing", "iOS App Project", "Final Review"], None),
    ("game-development", "Game Development", "Game Development", "Beginner", "3 months",
     ["Game Design Basics", "Unity Setup", "C# Basics", "2D Game Development",
      "Physics & Animation", "UI & Sound", "3D Basics", "Level Design",
      "Mobile Games", "Testing & Polish", "Game Project", "Publishing & Portfolio"], None),
    ("data-engineering", "Data Engineering", "Data Engineering", "Intermediate", "3 months",
     ["Data Engineering Basics", "Python for Data", "SQL Deep Dive", "Data Pipelines",
      "ETL & ELT", "Apache Spark Basics", "Cloud Data (AWS/GCP)", "Data Warehousing",
      "Streaming Data", "Data Quality & Testing", "Data Project",
      "Portfolio & Interviews"], None),
    ("product-management", "Product Management", "Product Management", "Beginner", "2 months",
     ["Product Basics", "User Research", "Product Strategy", "Roadmapping",
      "Agile & Scrum", "Analytics & Metrics", "Go-to-Market",
      "Product Case Study Project"], None),
    ("ecommerce", "E-commerce", "E-commerce", "Beginner", "2 months",
     ["E-commerce Basics", "Shopify Setup", "Product Pages & Pricing",
      "Payments & Shipping", "Store Design", "Marketing & SEO",
      "Ads & Social Selling", "Store Launch Project"], None),
]


def seed_library():
    """Insert any missing seed roadmaps and upgrade the existing
    system-seeded ones to the current complete content (every day with
    video, links and assignment). User-generated and admin roadmaps are
    never touched (they have a different created_by). Returns the number
    of roadmaps inserted or upgraded. Safe to run on every startup."""
    conn = connect()
    try:
        changed = 0
        for spec in SPECS:
            slug, title, goal, level, duration, weeks, detailed = spec
            data = build_roadmap(slug, title, goal, level, duration, weeks, detailed)
            desc = f"A complete {duration} roadmap to become a {title} — {len(weeks)} weeks, {data['total_days']} days."
            row = conn.execute(
                "SELECT created_by FROM roadmaps WHERE slug = ?", (slug,)).fetchone()
            if row is None:
                conn.execute(
                    """INSERT INTO roadmaps (slug, title, goal, level, duration, total_days,
                       description, data, is_library, times_used, created_by, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 'system', ?)""",
                    (slug, title, goal, level, duration, data["total_days"], desc,
                     jdumps(data), now_iso()),
                )
                changed += 1
            elif row["created_by"] == "system":
                # Upgrade the seed content in place (keeps title/level/
                # duration in case an admin changed them).
                conn.execute(
                    "UPDATE roadmaps SET total_days = ?, data = ? WHERE slug = ?",
                    (data["total_days"], jdumps(data), slug),
                )
                changed += 1
        conn.commit()
        return changed
    finally:
        conn.close()
