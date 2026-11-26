"""Seed library: 22 pre-built roadmaps with real outlines grounded in the
standard learning path for each field.

Week 1 of Web Developer matches the approved design exactly. Every other
week gets sensible day titles + an assignment (detail=false) — no invented
day-level filler.
"""
from .db import connect, jdumps, now_iso

DAY_PATTERNS = [
    ("Introduction to {t}", "Read the introduction and write a short summary in your own words."),
    ("{t} — core concepts", "Practise the core concepts with a small exercise."),
    ("{t} — hands-on practice", "Complete the practice exercises for today."),
    ("Build with {t}", "Build a small example using today's topic."),
    ("{t} — common patterns", "Review the patterns and note the common mistakes."),
    ("Mini project: {t}", "Build a mini project on today's topic and save it."),
    ("Review & recap: {t}", "Write a short recap of the week and list questions to revisit."),
]


def _week_days(topic, week_no, start_day, detailed_days=None):
    """detailed_days: optional dict {day_offset(0-6): full day dict} overriding."""
    days = []
    for i in range(7):
        if detailed_days and i in detailed_days:
            days.append(detailed_days[i])
            continue
        title_tpl, assignment = DAY_PATTERNS[i]
        days.append({
            "day": start_day + i,
            "title": title_tpl.format(t=topic),
            "learn": [f"{topic} — key ideas", f"{topic} — worked examples"],
            "video": None,
            "links": [],
            "assignment": assignment,
            "detail": False,
        })
    return days


def build_roadmap(slug, title, goal, level, duration, week_titles, detailed_week1=None):
    months = []
    day = 0
    for wi, wt in enumerate(week_titles):
        days = _week_days(wt, wi + 1, day + 1,
                          detailed_days=detailed_week1 if wi == 0 else None)
        day += 7
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append({"week": wi + 1, "title": wt, "days": days})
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
        "video": {"title": "HTML Crash Course", "source": "Traversy Media",
                  "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
        "links": [{"label": "MDN — HTML elements reference",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
                  {"label": "W3Schools — HTML Tutorial",
                   "url": "https://www.w3schools.com/html/"}],
        "assignment": "Create your first HTML file with a heading and a paragraph.",
        "detail": True},
    1: {"day": 2, "title": "HTML tags & elements",
        "learn": ["Headings, paragraphs, links & images",
                  "Lists — ordered & unordered",
                  "Semantic tags — header, nav, main, footer"],
        "video": {"title": "HTML Crash Course", "source": "Traversy Media",
                  "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
        "links": [{"label": "MDN — HTML elements reference",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
                  {"label": "W3Schools — HTML Tutorial",
                   "url": "https://www.w3schools.com/html/"}],
        "assignment": "Build a simple page with a heading, a paragraph, an image and a link.",
        "detail": True},
    2: {"day": 3, "title": "Forms & inputs",
        "learn": ["Form tags — form, input, label", "Input types — text, email, password",
                  "Buttons and submitting a form"],
        "video": {"title": "HTML Crash Course", "source": "Traversy Media",
                  "duration": "~1 hr", "url": "https://www.youtube.com/@TraversyMedia"},
        "links": [{"label": "MDN — HTML forms",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/form"},
                  {"label": "W3Schools — HTML Forms",
                   "url": "https://www.w3schools.com/html/html_forms.asp"}],
        "assignment": "Build a contact form with name, email and message fields.",
        "detail": True},
    3: {"day": 4, "title": "Build your first page",
        "learn": ["Putting tags together", "Structuring a full page",
                  "Checking your page in the browser"],
        "video": None,
        "links": [{"label": "MDN — HTML elements reference",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"}],
        "assignment": "Build a complete personal profile page using everything from this week.",
        "detail": True},
    4: {"day": 5, "title": "HTML tables & media",
        "learn": ["Tables — rows, columns, headers", "Images, audio and video",
                  "Alt text and accessibility basics"],
        "video": None,
        "links": [{"label": "W3Schools — HTML Tables",
                   "url": "https://www.w3schools.com/html/html_tables.asp"}],
        "assignment": "Add a table and an image gallery to your profile page.",
        "detail": True},
    5: {"day": 6, "title": "Semantic HTML in depth",
        "learn": ["Why semantic tags matter", "header, nav, main, section, article, footer",
                  "Accessibility and SEO basics"],
        "video": None,
        "links": [{"label": "MDN — HTML elements reference",
                   "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"}],
        "assignment": "Rewrite your profile page using only semantic tags.",
        "detail": True},
    6: {"day": 7, "title": "Week 1 review & mini project",
        "learn": ["What you learned this week", "What is still unclear"],
        "video": None,
        "links": [],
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
]


def seed_library():
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM roadmaps").fetchone()[0]
        if count > 0:
            return 0
        added = 0
        for spec in SPECS:
            slug, title, goal, level, duration, weeks, detailed = spec
            data = build_roadmap(slug, title, goal, level, duration, weeks, detailed)
            desc = f"A complete {duration} roadmap to become a {title} — {len(weeks)} weeks, {data['total_days']} days."
            conn.execute(
                """INSERT INTO roadmaps (slug, title, goal, level, duration, total_days,
                   description, data, is_library, times_used, created_by, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 'system', ?)""",
                (slug, title, goal, level, duration, data["total_days"], desc,
                 jdumps(data), now_iso()),
            )
            added += 1
        conn.commit()
        return added
    finally:
        conn.close()
