"""Synthetic training data for the Hunar roadmap model. Stdlib only.

Resource links use varied, realistic-shaped synthetic URLs (different domains,
paths and IDs per example), so the model learns to COPY links from tool results
and never to memorise them. Real links come from live search at inference time.

Missing-info and unrealistic-timeline examples are deliberately common and
varied (casual goal-only requests, partial profiles, 1-4 week deadlines, with
and without tool-result turns), because those behaviours must compete with
roadmap JSON generation.
"""
import collections, json, math, os, random, re, sys

random.seed(42)

def M(name, why, topics, practice, skill=""):
    return dict(name=name, why=why, practice=practice, skill=skill,
                topics=[dict(zip(("name", "explanation"), t.split(":", 1))) for t in topics.split(";")])

# role: (minimum hours for a beginner, [7 modules in learning order; last one is advanced])
ROLES = {
 "Data Analyst": (180, [
  M("Spreadsheet Skills","Spreadsheets are the daily tool for exploring data.","Formulas:Calculate values automatically;Lookups:Join data from two tables;Pivot tables:Summarise many rows fast;Charts:Show a pattern as a picture","Build a monthly sales summary.","excel"),
  M("Statistics Basics","It helps you avoid wrong conclusions.","Averages:Find the typical value;Spread:See how much values differ;Correlation:Check if two things move together;Sampling:Learn about many by studying a few","Describe a class marks dataset.","statistics"),
  M("SQL Fundamentals","Company data lives in databases and SQL gets it out.","SELECT and WHERE:Pick columns and filter rows;GROUP BY:Make totals per group;JOINs:Combine tables;Subqueries:Use one query inside another","Answer 10 questions about a shop database.","sql"),
  M("Python for Data","Python handles work too big for spreadsheets.","Variables and loops:The basics of code;pandas tables:Work with rows and columns;Filtering:Keep only useful rows;Plotting:Draw charts with code","Analyse a CSV file of movie ratings.","python"),
  M("Data Cleaning","Real data is messy and must be fixed first.","Missing values:Handle empty cells;Duplicates:Remove repeated rows;Data types:Store dates and numbers correctly;Outliers:Check unusual values","Clean a messy customer list.","data cleaning"),
  M("Dashboards with Power BI","Dashboards let others understand your findings.","Loading data:Bring files into the tool;Data model:Link tables together;Visuals:Choose the right chart;Storytelling:Explain what to do next","Make a one page sales dashboard.","power bi"),
  M("Advanced Analytics","It answers harder business questions.","Window functions:Compare rows in SQL;A/B testing:Compare two choices fairly;Cohort analysis:Track groups over time;Forecasting:Estimate future values","Report the result of an A/B test.","analytics")]),
 "Android Developer": (220, [
  M("Programming Basics","Every app is made of code.","Variables:Store values;Conditions:Make choices;Loops:Repeat work;Functions:Reuse steps","Build a tip calculator in the console.","programming"),
  M("Kotlin Fundamentals","Kotlin is a main language for Android.","Classes:Model real things;Null safety:Avoid missing value crashes;Collections:Hold many items;Lambdas:Pass behaviour around","Write a small library manager.","kotlin"),
  M("Android Basics","You learn how an app starts and runs.","Android Studio:The tool for building apps;Project files:Know where things live;Lifecycle:How screens start and stop;Debugging:Find and fix errors","Run your first app on an emulator.","android studio"),
  M("Jetpack Compose UI","Compose builds the screens users see.","Composables:Pieces of a screen;Layouts:Arrange items;State:Update the screen when data changes;Navigation:Move between screens","Build a to-do list app.","compose"),
  M("Data and Networking","Most apps save data and talk to servers.","REST APIs:Request data from a server;JSON:A text format for data;Coroutines:Do work without freezing;Room database:Save data on the phone","Build a weather app.","api"),
  M("Testing and Publishing","It makes your app reliable and public.","Unit tests:Check small parts;UI tests:Check screens;App signing:Prove the app is yours;Store listing:Describe your app","Prepare a release build.","testing"),
  M("App Architecture","Large apps need a clean structure.","MVVM:Separate screen and logic;Dependency injection:Supply objects from outside;Modularisation:Split the app into parts;Performance:Find slow code","Refactor your app into layers.","architecture")]),
 "Frontend Web Developer": (180, [
  M("HTML Basics","HTML gives a web page its structure.","Elements:Building blocks of a page;Links and images:Connect and show content;Forms:Collect input;Semantic tags:Describe the meaning of content","Make a personal profile page.","html"),
  M("CSS and Layout","CSS makes pages look good on any screen.","Selectors:Choose what to style;Box model:Space around elements;Flexbox and Grid:Arrange items;Responsive design:Fit phones and desktops","Style your profile page.","css"),
  M("JavaScript Fundamentals","JavaScript makes pages interactive.","Variables and functions:Basics of code;Arrays and objects:Group data;DOM:Change the page with code;Events:React to clicks","Build a to-do list.","javascript"),
  M("Git and GitHub","They save your history and show your work.","Commits:Save a snapshot;Branches:Try changes safely;Pull requests:Ask for review;Hosting:Put a site online","Publish your to-do list.","git"),
  M("APIs and Async Code","Apps need live data from servers.","Fetch:Request data;Promises:Handle later results;JSON:A text format for data;Error handling:Show helpful messages","Build a weather page.","api"),
  M("React Basics","React is widely used to build interfaces.","Components:Reusable page parts;Props:Pass data down;State:Remember changes;Routing:Switch between pages","Build a movie search app.","react"),
  M("Performance and Testing","Fast, tested sites keep users.","Lazy loading:Load only when needed;Accessibility:Make sites usable by all;Component tests:Check behaviour;TypeScript:Add types to catch errors","Audit and improve one of your apps.","typescript")]),
 "Backend Developer": (220, [
  M("Python Basics","Python is a friendly first server language.","Variables:Store values;Loops:Repeat work;Functions:Reuse steps;Files:Read and write data","Build a command line expense tracker.","python"),
  M("Git and Command Line","Developers use them every day.","Terminal:Control the computer with text;Commits:Save snapshots;Branches:Work safely;GitHub:Share code","Put your tracker on GitHub.","git"),
  M("Databases and SQL","Servers must store data safely.","Tables:Organise data;Queries:Ask for data;JOINs:Combine tables;Indexes:Make searches faster","Design a library database.","sql"),
  M("Web and HTTP","The web runs on requests and responses.","Requests:What a client asks;Status codes:How a server answers;REST:A common API style;JSON:A text format for data","Explore a public API.","http"),
  M("Building APIs","APIs are the main product of a backend.","FastAPI routes:Map web addresses to code;Validation:Reject bad input;Authentication:Check who the user is;Testing:Check that it works","Build a notes API.","fastapi"),
  M("Deployment","Your API must run for real users.","Linux servers:Where apps run;Docker:Package an app;Environment variables:Keep secrets out of code;Logs:See what happened","Deploy your notes API.","docker"),
  M("Scaling Systems","Popular apps need to handle heavy load.","Caching:Reuse results;Queues:Do slow work later;Load balancing:Share traffic;Monitoring:Spot problems early","Add caching and measure the speed.","system design")]),
 "Machine Learning Engineer": (450, [
  M("Python Programming","Most machine learning work uses Python.","Syntax:Basic rules of code;Functions:Reuse steps;Classes:Group data and actions;Libraries:Use code others wrote","Build a small quiz program.","python"),
  M("Math for ML","It explains how models learn.","Vectors and matrices:Lists and grids of numbers;Probability:Measure chance;Derivatives:Measure change;Gradient descent:Improve step by step","Code gradient descent for a line.","math"),
  M("Data Handling","Models are only as good as their data.","NumPy:Fast number arrays;pandas:Work with tables;Cleaning:Fix bad data;Visualisation:See patterns","Explore a house price dataset.","pandas"),
  M("Core Machine Learning","These methods solve many real problems.","Regression:Predict numbers;Classification:Predict groups;Evaluation:Measure quality;Overfitting:Memorising instead of learning","Predict house prices.","machine learning"),
  M("Deep Learning","It powers image and language systems.","Neural networks:Layers that learn patterns;PyTorch:A deep learning library;CNNs:Networks for images;Transformers:Networks for language","Train an image classifier.","deep learning"),
  M("Model Deployment","A model helps only when people can use it.","APIs:Serve predictions;Docker:Package the app;Versioning:Track models;Monitoring:Notice quality drops","Serve your model as an API.","docker"),
  M("LLMs and MLOps","Modern teams tune and run large models.","Fine tuning:Adapt a model;Retrieval:Give a model fresh facts;Pipelines:Automate training;Evaluation sets:Compare versions fairly","Fine tune a small model and compare it.","llm")]),
 "Cybersecurity Analyst": (250, [
  M("Computer Fundamentals","You must know systems before protecting them.","Hardware:Parts of a computer;Operating systems:Software that runs it;Files and permissions:Who can open what;Virtual machines:A computer inside a computer","Set up a practice virtual machine.","computer"),
  M("Networking Basics","Most attacks travel over networks.","IP addresses:Addresses of devices;Ports:Doors for services;DNS:Names to addresses;HTTP and HTTPS:How web pages travel","Map your own home network.","networking"),
  M("Linux Basics","Many security tools run on Linux.","Commands:Control by typing;Users:Manage accounts;Processes:Running programs;Logs:Records of events","Find failed logins in a sample log.","linux"),
  M("Security Principles","They guide every defence decision.","CIA triad:Secrecy, correctness and uptime;Encryption:Scramble data;Authentication:Prove identity;Common threats:Phishing and malware","Write a safety checklist for a small shop.","security basics"),
  M("Monitoring and SIEM","Analysts watch alerts to catch attacks.","Log collection:Gather records;Alerts:Warnings to check;Triage:Decide what is urgent;Reports:Explain what happened","Investigate alerts in a practice lab.","siem"),
  M("Incident Response","A clear plan limits damage.","Detection:Notice a problem;Containment:Stop the spread;Recovery:Restore systems;Lessons learned:Improve next time","Write an incident report.","incident response"),
  M("Threat Hunting","It finds attackers that alerts miss.","Hypotheses:A guess to test;ATT&CK:A list of attacker methods;Detection rules:Automate findings;Scripting:Speed up searches","Write and test a detection rule.","threat hunting")]),
 "Digital Marketer": (120, [
  M("Marketing Basics","It teaches who you sell to and why.","Audience:Who you want to reach;Value:Why they should care;Funnel:Steps to a purchase;Goals:What success means","Describe a customer for a local shop.","marketing"),
  M("Content Writing","Good words attract and persuade people.","Headlines:Earn attention;Structure:Make reading easy;Call to action:Ask for the next step;Editing:Cut what is not needed","Write three posts for one product.","writing"),
  M("Social Media","Many customers spend time there.","Platform choice:Go where your audience is;Content calendar:Plan posts;Engagement:Talk with people;Insights:See what worked","Plan two weeks of posts.","social media"),
  M("SEO Basics","It helps people find you on search.","Keywords:Words people search;On page SEO:Improve each page;Links:Trust from other sites;Search Console:Check search results","Improve one blog page.","seo"),
  M("Paid Advertising","Ads bring visitors quickly.","Campaigns:Organised sets of ads;Targeting:Choose who sees them;Budget:Control spending;Ad testing:Compare versions","Plan a small campaign on paper.","ads"),
  M("Analytics","Numbers show what to improve.","Traffic:Who visits;Conversions:Who takes action;Tracking links:Know the source;Reporting:Share findings","Write a one page report.","analytics"),
  M("Growth Strategy","It joins channels into one plan.","Positioning:How you differ;Retention:Keep customers;Experiments:Test ideas;Return on spend:Compare gain and cost","Create a 90 day growth plan.","strategy")]),
 "UI/UX Designer": (180, [
  M("Design Principles","They make screens clear and pleasant.","Hierarchy:What to see first;Colour:Guide attention;Typography:Readable text;Spacing:Group related items","Redesign a simple poster.","design"),
  M("User Research","Design should solve real user problems.","Interviews:Learn from people;Surveys:Ask many people;Personas:Describe typical users;Pain points:Find what hurts","Interview three people about one app.","research"),
  M("Wireframes","Sketches test ideas cheaply.","Sketching:Draw fast ideas;User flows:Steps to finish a task;Layout:Place items;Content first:Plan the words","Sketch a food order flow.","wireframing"),
  M("Figma","It is a popular design tool.","Frames:Screen containers;Components:Reusable parts;Auto layout:Self adjusting spacing;Styles:Consistent colours and text","Build five app screens.","figma"),
  M("Prototyping and Testing","Testing shows where users get stuck.","Clickable prototypes:Fake but usable screens;Test tasks:What users should try;Observation:Watch without helping;Iteration:Improve and retest","Test your screens with five people.","prototyping"),
  M("Portfolio Case Studies","Employers want to see your thinking.","Problem:What was wrong;Process:What you did;Decisions:Why you chose it;Results:What changed","Write one case study.","portfolio"),
  M("Design Systems","They keep large products consistent.","Tokens:Named design values;Component rules:When to use what;Accessibility:Design for everyone;Documentation:Help the team","Document a small design system.","design systems")]),
}
HELD_OUT = "UI/UX Designer"   # never trained on: measures behaviour on unseen roles

SYSTEM = ("You are Hunar, a friendly career coach. Use simple language. A roadmap needs goal, daily hours, "
 "time frame and level; ask for what is missing. Warn only when a timeline is clearly "
 "unrealistic (less than about half the time usually needed); if it is tight but possible, "
 "make the roadmap without warning. "
 "Roadmaps and module details are returned as JSON. Only use links found in tool results; "
 "copy the exact specific page link for the topic and the exact video link (youtube.com/watch), "
 "never a channel link or a website homepage. If there are none, write 'No verified resource found'. "
 "Always use exactly the time frame the user asked for.")
TOOLS = [{"type":"function","function":{"name":n,"description":d,"parameters":{"type":"object",
  "properties":{"query":{"type":"string"}},"required":["query"]}}} for n,d in
  (("tavily_search","Primary web research"),("ddgs_search","Fallback web search"))]
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
U = lambda c: {"role":"user","content":c}
A = lambda c: {"role":"assistant","content":c}

def fmt_num(x):
    x = float(x)
    return str(int(x)) if x.is_integer() else ("%g" % x)

def plural(n, unit):
    return f"{fmt_num(n)} {unit}" + ("" if float(n) == 1 else "s")

WARN_RATIO = 0.5  # warn only if available < 50% of usually-needed hours

def need_hours(role, level):
    return ROLES[role][0] * {"beginner": 1.0, "intermediate": 0.6, "expert": 0.35}[level]

def timeframe_days(p):
    return int(p.get("days") or p.get("weeks", p["months"] * 4) * 7)

def timeframe_label(p):
    if p.get("timeframe_unit") == "weeks":
        return plural(p["weeks"], "week")
    return plural(p["months"], "month")

def base_modules(role, level):
    pool = ROLES[role][1]
    return {"beginner": pool[:6], "intermediate": pool[2:7], "expert": pool[4:7]}[level]

def choose_known(role, level):
    skills = [x["skill"] for x in base_modules(role, level)[:-2] if x["skill"]]
    if not skills:
        return []
    return random.sample(skills, random.choice([0, 0, 1, min(2, len(skills))]))

def make_profile(role, level, daily, months=None, weeks=None, known=None):
    if weeks is not None:
        w = int(weeks)
        m = w / 4
        unit = "weeks"
    else:
        m = months
        w = int(m * 4)
        unit = "months"
    return dict(role=role, level=level, daily=daily, months=m, weeks=w, days=w * 7,
                timeframe_unit=unit,
                known=choose_known(role, level) if known is None else known)

WEEK_CHOICES = [2, 4, 6, 8, 10, 12, 16, 24]
MONTH_CHOICES = [1, 2, 3, 6]

def profile(role=None, level=None, daily=None, months=None, feasible=True, weeks=None):
    # Balanced timeframes: explicit week asks and month asks are equally
    # common and spread evenly, so the model learns to obey the asked
    # timeframe instead of defaulting to one length. Daily hours are then
    # chosen to satisfy feasibility WITHOUT resampling the timeframe
    # (resampling skewed v2/v3 toward long month-based plans).
    role = role or random.choice([r for r in ROLES if r != HELD_OUT])
    level = level or random.choice(["beginner", "intermediate", "expert"])
    need = need_hours(role, level)
    if weeks is not None:
        w, unit = int(weeks), "weeks"
    elif months is not None:
        w, unit = int(months * 4), "months"
    elif random.random() < 0.5:
        w, unit = random.choice(WEEK_CHOICES), "weeks"
    else:
        w, unit = random.choice(MONTH_CHOICES) * 4, "months"
    m = w / 4
    if daily is not None:
        d = daily
    else:
        opts = [0.5, 1, 1.5, 2, 3, 4, 5, 6]
        good = [x for x in opts if (x * w * 7 >= need * WARN_RATIO) == feasible]
        d = random.choice(good) if good else (6 if feasible else 0.5)
    return dict(role=role, level=level, daily=d, months=m, weeks=w, days=w * 7,
                timeframe_unit=unit, known=choose_known(role, level))

def modules_of(p):
    return [x for x in base_modules(p["role"], p["level"]) if x["skill"] not in p["known"]]

def ask_text(p):
    k = ", ".join(p["known"]) or "nothing"
    daily_label = plural(p["daily"], "hour")
    # Sometimes express a month-based plan in weeks too, so both units are understood.
    time_label = timeframe_label(p)
    return random.choice([
        f"I want to become a {p['role']}. I know {k}. {daily_label} daily, {time_label}, {p['level']}.",
        f"Goal: {p['role']}\nAlready know: {k}\nDaily time: {daily_label}\nTime frame: {time_label}\nLevel: {p['level']}",
        f"can u make a roadmap for {p['role'].lower()}? i have {time_label} and {daily_label} a day. level {p['level']}, i know {k}",
        f"I'm {p['level']} level and know {k}. In {time_label}, studying {daily_label} per day, I want a {p['role']} job. Plan it.",
        f"Please make a {p['role']} roadmap. Level: {p['level']}. I already know {k}. I can study {daily_label} every day for {time_label}.",
    ])

def distribute(total, n):
    return [total // n + (1 if i < total % n else 0) for i in range(n)]

def allocate_phase_weeks(weeks, chunks):
    """Integer phase weeks, at least 1 each, summing exactly to the timeframe."""
    weights = [len(c) for c in chunks]
    raw = [weeks * w / sum(weights) for w in weights]
    alloc = [max(1, int(x)) for x in raw]
    while sum(alloc) > weeks:
        i = max((j for j in range(len(alloc)) if alloc[j] > 1),
                key=lambda j: alloc[j] - raw[j])
        alloc[i] -= 1
    while sum(alloc) < weeks:
        i = max(range(len(alloc)), key=lambda j: raw[j] - alloc[j])
        alloc[i] += 1
    assert sum(alloc) == weeks
    return alloc

def roadmap(p):
    mods = modules_of(p)
    weeks = int(p.get("weeks") or p["months"] * 4)
    total_days = weeks * 7
    # Normally 2-3 phases; never more phases than available weeks.
    phase_count = min(3, weeks, len(mods))
    size = -(-len(mods) // phase_count)
    chunks = [mods[i:i + size] for i in range(0, len(mods), size)]
    # A 4-module roadmap naturally gives 2 chunks; keep that shape.
    if len(chunks) > weeks:
        size = -(-len(mods) // weeks)
        chunks = [mods[i:i + size] for i in range(0, len(mods), size)]
    phase_weeks = allocate_phase_weeks(weeks, chunks)
    if len(chunks) == 1:
        names = ["Complete Plan"]
    elif len(chunks) == 2 and len(mods) == 4:
        names = ["Foundations", "Core Skills"]
    elif len(chunks) == 2:
        names = ["Foundations", "Build and Apply"]
    else:
        names = ["Foundations", "Core Skills", "Build and Apply"]
    why = {
        "Complete Plan": "Learn the needed skills in order.",
        "Foundations": "Start with what everything else needs.",
        "Core Skills": "Learn the main tools of the job.",
        "Build and Apply": "Turn skills into real work.",
    }
    phases = []
    for pi, (chunk, pw) in enumerate(zip(chunks, phase_weeks)):
        days = distribute(pw * 7, len(chunk))
        phases.append({
            "order": pi + 1,
            "name": names[pi],
            "why": why[names[pi]],
            "duration_weeks": pw,
            "modules": [
                {"id": f"{pi + 1}.{i + 1}", "name": m["name"], "why": m["why"],
                 "duration_days": days[i]}
                for i, m in enumerate(chunk)
            ],
        })
    total_hours = total_days * p["daily"]
    out = {
        "summary": {
            "goal": p["role"],
            "level": p["level"],
            "daily_hours": p["daily"],
            "timeframe_weeks": weeks,
            "overview": f"{len(mods)} modules in order, about {fmt_num(total_hours)} hours in total.",
        },
        "prerequisites": [
            {"name": "Basic computer use", "why": "You will practise on a computer.",
             "already_known": p["level"] != "beginner"}
        ] + [
            {"name": k, "why": "You told me you know this, so it is skipped.",
             "already_known": True}
            for k in p["known"]
        ],
        "phases": phases,
        "final_project": f"Make one complete {p['role']} project and share it in a portfolio.",
        "next_steps": "Which module do you want in detail? Tell me its name or number.",
    }
    # Consistency is part of the label: fail loudly rather than teach bad arithmetic.
    assert sum(m["duration_days"] for ph in phases for m in ph["modules"]) == total_days
    assert sum(ph["duration_weeks"] for ph in phases) == weeks
    assert out["summary"]["overview"].startswith(f"{len(mods)} modules")
    return out

def flat(r):
    return [m for ph in r["phases"] for m in ph["modules"]]

def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

def token(n=8):
    return "".join(random.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
                   for _ in range(n))

def link(kind, topic):
    """Realistic-shaped synthetic links.

    Domains, paths and IDs vary per example, so memorising a URL pattern cannot
    produce the right answer: the only reliable behaviour is copying the exact
    URL from the tool result in context.
    """
    slug = slugify(topic)
    tok = token(random.choice([7, 8, 10, 11]))
    if kind == "video":
        title = random.choice([
            f"{topic} video lesson",
            f"{topic} tutorial for beginners",
            f"Learn {topic} step by step",
            f"{topic} full course",
        ])
        url = random.choice([
            f"https://www.youtube.com/watch?v={token(11)}",
            f"https://youtu.be/{token(11)}",
            f"https://vimeo.com/{random.randrange(100000000, 999999999)}",
            f"https://watch.skillpath.academy/courses/{slug}/lessons/{tok}",
            f"https://videos.codecampus.io/learn/{slug}-{tok}",
            f"https://learn.devlessons.io/video/{slug}/{tok}",
        ])
    elif kind == "docs":
        title = random.choice([
            f"{topic} guide",
            f"{topic} documentation",
            f"{topic} handbook",
            f"Getting started with {topic}",
        ])
        url = random.choice([
            f"https://docs.devpath.dev/{slug}/getting-started",
            f"https://learn.skillpath.academy/docs/{slug}",
            f"https://handbook.webcraft.dev/guides/{slug}?level=beginner",
            f"https://developer.mozilla.org/en-US/docs/Learn/{slug.replace('-', '_')}",
            f"https://learn.microsoft.com/en-us/training/paths/{slug}/",
            f"https://guides.codecampus.io/{slug}/{tok}",
        ])
    else:  # article
        title = random.choice([
            f"{topic} skills",
            f"How to become a {topic}",
            f"{topic} career guide",
            f"What employers want from a {topic}",
        ])
        url = random.choice([
            f"https://blog.devpath.dev/{slug}-{tok}",
            f"https://articles.skillpath.academy/careers/{slug}",
            f"https://www.freecodecamp.org/news/{slug}-{tok}/",
            f"https://journal.codecampus.io/guides/{slug}",
            f"https://learn.devlessons.io/articles/{slug}",
        ])
    return {"type": kind, "title": title, "url": url}

def search(query, found, tool="tavily_search"):
    return [{"role": "assistant", "content": "", "tool_calls": [
                {"type": "function", "function": {"name": tool, "arguments": {"query": query}}}]},
            {"role": "tool", "name": tool, "content": J(found)}]

def maybe_role_search(p, probability=0.35):
    if random.random() >= probability:
        return []
    found = {"results": [{**link("article", p["role"]),
             "snippet": "Employers ask for: " + ", ".join(m["name"] for m in modules_of(p))}]}
    return search(f"{p['role']} skills required job market", found)

def distractor_links(topic):
    """Channel/homepage URLs that appear in real search results but must
    NEVER be copied: only the specific video/page link is a resource."""
    slug = slugify(topic)
    return [
        {"type": "video", "title": f"{topic} Academy - YouTube channel",
         "url": random.choice([
             f"https://www.youtube.com/@{slug.replace('-', '')}academy",
             f"https://www.youtube.com/channel/UC{token(22)}",
             f"https://www.youtube.com/c/{slug.replace('-', '')}tutorials"])},
        {"type": "docs", "title": f"{topic} learning site",
         "url": random.choice([
             "https://www.youtube.com/",
             f"https://{slug.replace('-', '')}academy.com/",
             "https://learn.skillpath.academy/",
             "https://docs.devpath.dev/"])},
    ]

def research(topic, status):
    """Returns (tool messages, resources). status: ok | fallback | down"""
    res = [link("video", topic), link("docs", topic)]
    shown = res + distractor_links(topic) if random.random() < 0.6 else res
    random.shuffle(shown)
    q = f"best free {topic} video and documentation"
    if status == "ok":
        return search(q, {"results": shown}), res
    fail = {"error": "service unavailable"}
    if status == "fallback":
        return search(q, fail) + search(q, {"results": shown}, "ddgs_search"), res
    return search(q, fail) + search(q, fail, "ddgs_search"), []

def detail(r, idx, res, live=True):
    mods = flat(r)
    m = mods[idx]
    src = next(x for x in ROLES[r["summary"]["goal"]][1] if x["name"] == m["name"])
    nxt = mods[idx + 1] if idx + 1 < len(mods) else None
    topics = [{"name": t["name"],
               "explanation": (f"{t['explanation']}. This is part of {m['name']}: "
                               f"study it, then practise it in a small example "
                               f"before moving to the next topic.")}
              for t in src["topics"]]
    out = {**m, "topics": topics,
           "resources": [{**x, "verified": True} for x in res] or "No verified resource found",
           "practice": src["practice"],
           "next": f"{nxt['id']} {nxt['name']}" if nxt else "Final project"}
    if not live:
        out["note"] = "Live research was not available, so this comes from my training knowledge."
    return out

def status():
    return random.choices(["ok", "fallback", "down"], [85, 10, 5])[0]

def ex_overview(p):
    return [U(ask_text(p))] + maybe_role_search(p, 0.35) + [A(J(roadmap(p)))]

def mention(m, i):
    short = m["name"].split()[0].lower()
    ords = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh"]
    typo = short[:-2] + short[-1] + short[-2] if len(short) > 4 else short
    return random.choice([f"Module {i + 1}", m["id"], f"the {ords[i]} one",
                          f"Tell me more about {m['name']}", f"{short} details",
                          f"What about the {short} part?", f"{typo} details pls",
                          f"explain {m['id']} plz"])

def ex_detail(p):
    r = roadmap(p)
    mods = flat(r)
    i = random.randrange(len(mods))
    st = status()
    tools, res = research(mods[i]["name"], st)
    return [U(ask_text(p)), A(J(r)), U(mention(mods[i], i))] + tools + [A(J(detail(r, i, res, st != "down")))]

def ex_full(p):
    p = {**p, "level": "expert"}
    r = roadmap(p)
    st = status()
    tools = []
    full = json.loads(J(r))
    all_res = []
    for m in flat(r):
        t, res = research(m["name"], st)
        tools += t
        all_res.append(res)
    i = 0
    for ph in full["phases"]:
        for k in range(len(ph["modules"])):
            ph["modules"][k] = detail(r, i, all_res[i], st != "down")
            i += 1
    full["next_steps"] = "Start with the first module and finish its practice task."
    return [U(ask_text(p) + " Give me the full roadmap with resources.")] + tools + [A(J(full))]

MISSING_QUESTIONS = {
    "goal": "What career goal do you want a roadmap for?",
    "daily hours": "How many hours can you study each day?",
    "time frame": "In how many weeks or months do you want to be ready?",
    "level": "Are you a beginner, intermediate or expert?",
}

def missing_question(gone):
    order = ["goal", "daily hours", "time frame", "level"]
    questions = [MISSING_QUESTIONS[g] for g in order if g in gone]
    intro = random.choice([
        "Great goal! ",
        "I can make that roadmap for you. ",
        "Happy to help. ",
        "Sure, I can plan that. ",
        "",
    ])
    lead = random.choice([
        "First tell me: ",
        "I just need a little more detail. ",
        "Before I make the plan, please tell me: ",
        "",
    ]) if len(questions) > 1 else ""
    return intro + lead + " ".join(questions)

def goal_only_text(role):
    low = role.lower()
    return random.choice([
        f"I want to become a {role}, make me a roadmap",
        f"I want to become a {role}. Please make a roadmap for me.",
        f"Can you make a roadmap for {low}?",
        f"can u make a roadmap for {low}?",
        f"Roadmap for {role} please",
        f"I need a {role} roadmap.",
        f"Please plan my {role} learning path.",
        f"How do I become a {role}?",
        f"I want to learn {low}. Make me a plan.",
        f"mujhe {low} banna hai, roadmap bana do",
        f"mujhe {low} seekhna hai, roadmap chahiye",
        f"{role} ka roadmap bana do please",
        f"I want a career as a {role}. Where do I start?",
        f"Make a complete roadmap to become a {role}.",
    ])

def partial_text(p, gone, include_known):
    """A request that gives the goal and only the fields not in `gone`."""
    if len(gone) == 3:
        return goal_only_text(p["role"])
    present = []
    if include_known and p["known"]:
        present.append(("known", ", ".join(p["known"])))
    if "daily hours" not in gone:
        present.append(("daily", plural(p["daily"], "hour")))
    if "time frame" not in gone:
        # Teach both month and week phrasings for the supplied time frame.
        present.append(("time", timeframe_label(p)))
    if "level" not in gone:
        present.append(("level", p["level"]))
    style = random.random()
    if style < 0.30:
        lines = [f"Goal: {p['role']}"]
        labels = {"known": "Already know", "daily": "Daily time",
                  "time": "Time frame", "level": "Level"}
        lines += [f"{labels[k]}: {v}" for k, v in present]
        return "\n".join(lines)
    fragments = []
    for k, v in present:
        fragments.append({
            "known": random.choice([f"I know {v}", f"I already know {v}"]),
            "daily": random.choice([f"I can study {v} a day", f"{v} daily",
                                    f"daily time {v}"]),
            "time": random.choice([f"I have {v}", f"time frame {v}",
                                   f"I want to be ready in {v}"]),
            "level": random.choice([f"I am {v}", f"level {v}",
                                    f"my level is {v}"]),
        }[k])
    opener = random.choice([
        f"I want to become a {p['role']}",
        f"Please make a {p['role']} roadmap",
        f"can u make a roadmap for {p['role'].lower()}?",
        f"mujhe {p['role'].lower()} banna hai, roadmap bana do",
        f"I need a roadmap for {p['role']}",
    ])
    return opener + ". " + ", ".join(fragments) + "."

def missing_reply(p, gone):
    parts = {
        "daily hours": f"{plural(p['daily'], 'hour')} a day",
        "time frame": timeframe_label(p),
        "level": p["level"],
    }
    return ", ".join(parts[g] for g in ["daily hours", "time frame", "level"] if g in gone)

def ex_missing(_):
    # A small share does not even name the goal.
    if random.random() < 0.08:
        first = random.choice([
            "I want a roadmap to learn a tech skill.",
            "Please make me a career roadmap.",
            "mujhe ek roadmap bana do",
            "I need a study plan for a new career.",
        ])
        return [U(first), A(missing_question(
            ["goal", "daily hours", "time frame", "level"]))]

    p = profile()  # complete, feasible underlying profile; some fields are withheld
    gone = random.choices(
        [["daily hours", "time frame", "level"],
         ["daily hours", "time frame"],
         ["daily hours", "level"],
         ["time frame", "level"],
         ["daily hours"],
         ["time frame"],
         ["level"]],
        weights=[34, 13, 11, 11, 11, 10, 10],
    )[0]
    include_known = bool(p["known"]) and random.random() < 0.55
    first = partial_text(p, gone, include_known)
    ask = missing_question(gone)

    # Most examples END with the question. Previously every missing example
    # continued to a roadmap, and the goal-only/casual form never appeared, so
    # a bare request looked like an overview prompt and the model guessed.
    if random.random() < 0.68:
        return [U(first)] + maybe_role_search(p, 0.35) + [A(ask)]

    full = {**p, "known": p["known"] if include_known else []}
    return ([U(first), A(ask), U(missing_reply(p, gone))]
            + maybe_role_search(p, 0.25) + [A(J(roadmap(full)))])

def ex_vague(_):
    goal = random.choice(["something in IT", "a tech job", "computers", "online work",
                          "something creative", "a good career"])
    return [U(f"I want to learn {goal}. 2 hours a day, 6 months, beginner."),
            A("Happy to help! Which sounds most fun to you: making apps or websites, "
              "working with data, protecting systems, design, or marketing?")]

def unrealistic(p):
    need = need_hours(p["role"], p["level"])
    have = p["daily"] * timeframe_days(p)
    if p.get("timeframe_unit") == "weeks":
        needed_label = plural(math.ceil(need / (p["daily"] * 7)), "week")
    else:
        needed_label = plural(math.ceil(need / (p["daily"] * 28)), "month")
    first = modules_of(p)[0]["name"]
    return (f"I want to be honest with you: this plan is too short. You have about "
            f"{fmt_num(have)} hours, but {p['role']} usually needs at least "
            f"{fmt_num(need)} at your level. You can take about {needed_label} "
            f"at the same daily time, or keep {timeframe_label(p)} and learn only "
            f"the first part: {first}. Which do you prefer?")

def extreme_unrealistic_profile():
    """1-4 week deadlines (the exact shape that failed live) and short months."""
    for _ in range(200):
        role = random.choice([r for r in ROLES if r != HELD_OUT])
        level = random.choices(["beginner", "intermediate", "expert"],
                               weights=[55, 30, 15])[0]
        daily = random.choice([0.5, 1, 1, 1.5, 2, 2, 3])
        if random.random() < 0.72:
            p = make_profile(role, level, daily, weeks=random.choice([1, 2, 2, 3, 4]))
        else:
            p = make_profile(role, level, daily, months=random.choice([1, 1, 2, 3]))
        have = p["daily"] * timeframe_days(p)
        if have < need_hours(role, level) * WARN_RATIO and modules_of(p):
            return p
    return profile(feasible=False)

def ex_unrealistic(_):
    # Mostly extreme short deadlines; some near-threshold cases teach the boundary.
    p = extreme_unrealistic_profile() if random.random() < 0.82 else profile(feasible=False)
    return [U(ask_text(p))] + maybe_role_search(p, 0.35) + [A(unrealistic(p))]

def ex_edit(p):
    r = roadmap(p)
    feas = random.random() < 0.7
    if feas:
        q = profile(p["role"], p["level"], feasible=True)
    elif random.random() < 0.55:
        # Editing down to an impossible 1-4 week deadline must also warn.
        for _ in range(100):
            q = make_profile(p["role"], p["level"],
                             random.choice([0.5, 1, 1.5, 2, 3]),
                             weeks=random.choice([1, 2, 3, 4]))
            if q["daily"] * timeframe_days(q) < need_hours(q["role"], q["level"]) * WARN_RATIO:
                break
    else:
        q = profile(p["role"], p["level"], feasible=False)
    q["known"] = p["known"]
    daily_label = plural(q["daily"], "hour")
    time_label = timeframe_label(q)
    msg = random.choice([
        f"I only have {daily_label} a day now, and {time_label}.",
        f"change my plan to {time_label} with {daily_label} daily",
        f"Update it please: {daily_label} per day, {time_label} total.",
    ])
    return [U(ask_text(p)), A(J(r)), U(msg),
            A(J(roadmap(q)) if feas else unrealistic(q))]

def tight_profile():
    """Borderline-feasible: 50-100% of usually-needed hours. Must generate."""
    for _ in range(300):
        role = random.choice([r for r in ROLES if r != HELD_OUT])
        level = random.choices(["beginner", "intermediate", "expert"],
                               weights=[55, 30, 15])[0]
        daily = random.choice([1, 1.5, 2, 2, 3, 4])
        need = need_hours(role, level)
        ratio = random.uniform(WARN_RATIO, 1.0)
        weeks = max(2, round(need * ratio / (daily * 7)))
        p = make_profile(role, level, daily, weeks=weeks)
        have = daily * timeframe_days(p)
        if WARN_RATIO <= have / need <= 1.05 and modules_of(p):
            return p
    return profile()

def ex_tight(_):
    p = tight_profile()
    return [U(ask_text(p))] + maybe_role_search(p, 0.35) + [A(J(roadmap(p)))]

def ex_insist(_):
    """Warned user confirms keeping the timeframe: generate, do not re-warn."""
    p = extreme_unrealistic_profile()
    confirm = random.choice([
        f"Keep {timeframe_label(p)} please, make the roadmap anyway.",
        "I understand, but I only have this much time. Please make the plan.",
        f"Phir bhi {timeframe_label(p)} ka roadmap bana do.",
        "Okay, make the best plan possible in this time.",
    ])
    return [U(ask_text(p)), A(unrealistic(p)), U(confirm), A(J(roadmap(p)))]

def ex_unclear(p):
    r = roadmap(p)
    listing = "; ".join(f"{m['id']} {m['name']}" for m in flat(r))
    msg = random.choice(["tell me about the cooking part", "what about module 15?",
                         "explain the blockchain one"])
    return [U(ask_text(p)), A(J(r)), U(msg),
            A(f"I could not find that module. Here is your list: {listing}. "
              "Which one do you want?")]

CHAT = [("hi", "Hi! I'm Hunar, your career coach. Do you want to chat, or plan a learning path?"),
        ("Will I get a job in 3 months?", "I can't promise a job. It depends on your practice, your projects and the market. I can help you build skills and a portfolio."),
        ("I feel lost and don't know what to study", "That is very common. What do you enjoy more: building things, working with numbers, design, or talking to people?"),
        ("what is an API?", "An API is a way for two programs to talk. For example, a weather app asks a server for today's weather through an API."),
        ("I missed a week of study", "That's okay. Start again with a short session today. If your daily time changed, tell me and I will adjust your plan."),
        ("Do I need a degree to work in tech?", "Some employers ask for one, others care more about skills and projects. Check job posts for the role you want."),
        ("thanks!", "You're welcome! Keep going, one small step at a time."),
        ("hello", "Hello! Tell me your career goal, or ask me anything about learning."),
        ("how are you?", "I'm doing well, thanks. What would you like to learn or plan today?"),
        ("I am scared of coding", "That is normal at the start. Begin with one small topic and one tiny practice task; confidence grows from finishing small things."),
        ("How do I stay consistent?", "Study at the same time each day, keep sessions small, and track what you finish. A short session is better than skipping the day."),
        ("Should I learn Python or JavaScript first?", "It depends on your goal: Python is common for data and backend work, JavaScript is essential for websites. Tell me your goal and I will guide you."),
        ("What is a portfolio?", "A portfolio is a collection of your best projects. It shows employers what you can actually build."),
        ("I failed a test today", "One test does not decide your future. Review the mistakes, practise those topics again, and try a smaller test next."),
        ("Can I learn with only a phone?", "You can learn concepts and watch lessons on a phone, but for coding practice a computer helps a lot. Start with theory and small exercises."),
        ("What does beginner mean?", "Beginner means you are starting or know only a little. Intermediate means you can already build small things. Expert means you can work independently on larger projects."),
        ("bye", "Goodbye! Come back whenever you want to continue your plan."),
        ("ok", "Okay. Tell me your goal whenever you are ready, and I will help you plan it."),
        ("I don't have much money for courses", "Many good resources are free. Focus on one roadmap, free documentation and practice projects instead of buying many courses."),
        ("How long should I practise daily?", "Even 30 focused minutes daily can work if you are consistent. More time usually means faster progress, but consistency matters most.")]
def ex_chat(_):
    q, a = random.choice(CHAT)
    return [U(q), A(a)]

_TF_CYCLE = [("weeks", 4), ("weeks", 6), ("weeks", 8), ("weeks", 12),
             ("months", 1), ("months", 2), ("months", 3), ("weeks", 2),
             ("weeks", 10), ("weeks", 16), ("weeks", 24), ("months", 6)]
_tf_i = [0]

def ex_timeframe(_):
    """Same kinds of roles at every asked timeframe, in both units.
    Gold timeframe_weeks must equal exactly what the user asked."""
    unit, val = _TF_CYCLE[_tf_i[0] % len(_TF_CYCLE)]
    _tf_i[0] += 1
    role = random.choice([r for r in ROLES if r != HELD_OUT])
    level = random.choices(["beginner", "intermediate", "expert"], [50, 30, 20])[0]
    weeks = val if unit == "weeks" else val * 4
    need = need_hours(role, level)
    opts = [x for x in [1, 1.5, 2, 3, 4, 5, 6]
            if x * weeks * 7 >= need * WARN_RATIO]
    daily = random.choice(opts) if opts else 6
    p = make_profile(role, level, daily,
                     weeks=val if unit == "weeks" else None,
                     months=val if unit == "months" else None)
    return [U(ask_text(p))] + maybe_role_search(p, 0.2) + [A(J(roadmap(p)))]

# Missing/unrealistic are deliberately a much larger share than before
# (was 200 attempts each): those behaviours must compete with roadmap JSON.
KINDS = [(ex_overview, 700), (ex_timeframe, 650), (ex_detail, 900), (ex_full, 200), (ex_missing, 550),
         (ex_vague, 40), (ex_unrealistic, 350), (ex_tight, 450), (ex_insist, 200),
         (ex_edit, 220), (ex_unclear, 100), (ex_chat, 80)]

def build(fn, p):
    return {"kind": fn.__name__[3:],
            "messages": [{"role": "system", "content": SYSTEM}] + fn(p),
            "tools": TOOLS}

def user_key(row):
    return tuple(str(m.get("content", "")) for m in row["messages"]
                 if m["role"] == "user")

def split_rows(rows):
    """80/10/10 split grouped by exact user prompts.

    Grouping guarantees the same user prompt tuple can never appear in both
    train and test (the old row shuffle allowed 3 exact overlaps).
    """
    groups = {}
    for row in rows:
        groups.setdefault(user_key(row), []).append(row)
    group_list = list(groups.values())
    random.shuffle(group_list)
    group_list.sort(key=len, reverse=True)  # stable: keeps shuffle within sizes

    fractions = {"train": 0.8, "val": 0.1, "test": 0.1}
    kind_totals = collections.Counter(r["kind"] for r in rows)
    targets = {name: {kind: total * frac for kind, total in kind_totals.items()}
               for name, frac in fractions.items()}
    total_targets = {name: len(rows) * frac for name, frac in fractions.items()}
    assigned = {name: collections.Counter() for name in fractions}
    assigned_total = {name: 0 for name in fractions}
    splits = {name: [] for name in fractions}

    for group in group_list:
        group_kinds = collections.Counter(r["kind"] for r in group)
        best_name, best_score = None, None
        for name in fractions:
            score = 0.0
            for kind, count in group_kinds.items():
                target = max(targets[name][kind], 1.0)
                before = assigned[name][kind] - targets[name][kind]
                after = before + count
                score += (after * after - before * before) / target
            before_total = assigned_total[name] - total_targets[name]
            after_total = before_total + len(group)
            score += (after_total * after_total - before_total * before_total) / max(total_targets[name], 1.0)
            if best_score is None or score < best_score:
                best_name, best_score = name, score
        splits[best_name].extend(group)
        assigned[best_name].update(group_kinds)
        assigned_total[best_name] += len(group)

    for part in splits.values():
        random.shuffle(part)
    return splits

def main(out="data"):
    os.makedirs(out, exist_ok=True)
    rows, seen = [], set()
    for fn, n in KINDS:
        for _ in range(n):
            ex = build(fn, profile())
            key = J([m.get("content") for m in ex["messages"]])
            if key not in seen:
                seen.add(key)
                rows.append(ex)
    random.shuffle(rows)
    splits = split_rows(rows)

    unseen, unseen_seen = [], set()
    train_user_keys = {user_key(r) for r in splits["train"]}
    for fn in (ex_overview, ex_detail):
        made = 0
        while made < 40:
            ex = build(fn, profile(HELD_OUT))
            key = J([m.get("content") for m in ex["messages"]])
            if key in unseen_seen or user_key(ex) in train_user_keys:
                continue
            unseen_seen.add(key)
            unseen.append(ex)
            made += 1

    for name, part in (("test", splits["test"]), ("val", splits["val"]),
                       ("train", splits["train"]), ("unseen_role", unseen)):
        with open(f"{out}/{name}.jsonl", "w") as f:
            f.writelines(J(x) + "\n" for x in part)
        kinds = dict(sorted(collections.Counter(x["kind"] for x in part).items()))
        print(name, len(part), kinds)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data")
