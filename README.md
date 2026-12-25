<div align="center">

# 🎓 Hunar Roadmap

### Chat-First AI Career Coach

![Hunar Roadmap project poster](docs/project-poster.jpg)

<p>
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img alt="Tailwind CSS" src="https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Python-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
  <img alt="Hunar Model" src="https://img.shields.io/badge/Hunar_Model-Qwen3--1.7B_LoRA-7C3AED?style=for-the-badge" />
  <img alt="Tavily" src="https://img.shields.io/badge/Tavily-Live_Search-111827?style=for-the-badge" />
</p>

**Tell Hunar your goal — it asks the right questions, then builds a complete
day-by-day learning roadmap fitted to your level, your timeframe and your
daily study time, with real study links, video lectures, assignments and
daily progress tracking.**

</div>

---

## ✨ What Hunar does

Hunar Roadmap is a **chat-first** career-coach web app. The website opens
straight on **Chat**. The user logs in (or registers), completes their
profile — by filling it in themselves, or by letting the agent ask questions
in chat — and the agent builds a complete day-by-day roadmap for their goal,
shown on the Roadmap page with daily topics, study material, video lectures
and assignments.

- 🤖 **Our own trained model** builds the roadmap first, from the user's
  goal + profile — a pre-built library is only a fallback, never served as
  a ready-made answer.
- 🔗 **Real links, never invented** — every day's study and video links come
  from live web search (Tavily) at generation time and point to the exact
  topic page or video, never a homepage or channel page.
- 💬 **Everything in chat** — profile, roadmap, tasks, progress and roadmap
  updates are managed through chat. Only Settings is a separate page.
- 💾 **Saved for reuse** — a model-built roadmap is saved in the database;
  the next user with the exact same goal + level + weeks + daily hours gets
  it instantly, and a different requirement always gets its own roadmap.
- 📱 **Premium on both screens** — mobile feels like an app (bottom bar,
  side drawer), desktop feels like a website (slim icon rail), one violet /
  soft-lavender theme in light and dark mode.

---

## 🧭 How it works — in simple words

1. **You open the website** and land straight on the Chat page, like a
   messaging app. No complicated menus to learn.
2. **You log in** (or create an account in seconds). Google sign-in and
   forgot-password by email code are built in.
3. **You tell Hunar your goal** — for example *"I want to become a Web
   Developer in 3 months, I can study 2 hours a day"*. If anything is
   missing, the agent asks simple questions in chat, the same way a human
   counsellor would.
4. **The model builds your roadmap** for exactly the timeframe and daily
   hours you asked for — one clear topic per day, no repeated headings,
   material, videos or assignments.
5. **Live search fills in real links** for every day's topic: the exact
   study page and the exact video lecture.
6. **Your roadmap is saved** in the database, so the same requirement is
   served instantly next time.
7. **You study, submit your assignment** (file, picture or link) and mark
   the day done. Progress, streak and daily report update automatically,
   with a gentle reminder if a task is pending.
8. **An admin panel** runs the whole system behind the scenes: users,
   roadmap library, AI providers and keys, reports and every website
   setting — manageable from mobile or desktop.

### User flow

```mermaid
flowchart TB
    subgraph START["🚀 Getting started"]
        direction LR
        A["🌐 Chat page<br/>opens first"] --> B{"Logged in?"}
        B -- No --> C["🔐 Login / Register"] --> D{"Profile<br/>complete?"}
        B -- Yes --> D
        D -- No --> E["📝 Fill profile or<br/>agent questions"] --> F["💬 Ask for roadmap<br/>goal · weeks · daily hours"]
        D -- Yes --> F
    end
    subgraph BUILD["🗓️ Roadmap building &amp; daily learning"]
        direction LR
        G{"Same roadmap<br/>already saved?"}
        G -- Yes --> H["⚡ Instant reuse<br/>from database"] --> L["🗓️ Roadmap page<br/>one topic / day"]
        G -- No --> I["🤖 Model builds<br/>personal roadmap"] --> J["🔗 Tavily live links<br/>exact page + video"] --> K["💾 Saved to DB<br/>for reuse"] --> L
        L --> M["✅ Daily task<br/>+ progress report"] --> N{"Task<br/>pending?"}
        N -- Yes --> O["🔔 Gentle<br/>reminder"]
    end
    F --> G
```

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["📱💻 React frontend<br/>User + Admin"] --> API["FastAPI /api"]
    API --> AGENT["Chat agent"]
    API --> ENGINE["Roadmap engine"]
    ENGINE --> SEARCH["Tavily search"] --> TAVILY["Tavily API"]
    AGENT --> ROUTER["LLM router<br/>failover"]
    ENGINE --> ROUTER
    ROUTER --> HUNAR["🎓 Hunar Model<br/>Qwen3-1.7B + LoRA v6"]
    ROUTER --> CUSTOM["Custom models<br/>OpenAI-compatible"]
    API <--> DB[("🗄️ SQLite DB")]
    ENGINE <--> DB
```

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS v4, React Router |
| Backend | FastAPI, Uvicorn, SQLite, PyJWT, httpx, cryptography (Fernet) |
| AI model | Qwen3-1.7B + LoRA fine-tuning (Unsloth QLoRA), trained on our own dataset v6 |
| Live data | Tavily live search + extract (real-time links and answers) |
| Hosting | Render (live site), GitHub Codespaces (dev) — free tier only |

---

## 👤 User side

| Page | Route | Purpose |
|---|---|---|
| Home / Chat | `/` | Welcome, suggested roadmap chips, chat with the agent, voice input, upload, model switcher (admin-configured models only), chat history drawer |
| Login | `/login` | Sign-in with lockout (tries left), show/hide password, Google sign-in when configured |
| Register | `/register` | Create account (empty form, no example data) |
| Forgot Password | `/forgot-password` | 6-digit email code → set a new password |
| Complete Profile | `/profile/complete` | Fill it yourself, or "Let Hunar ask me in chat" |
| Roadmap | `/roadmap` | Week-by-week, day-by-day plan; each day: what you'll learn → video lecture → study resources → assignment → submit |
| Tasks & Report | `/tasks` | Today's tasks, daily report, progress, streak |
| Profile | `/profile` | Goal, summary, interests, level & skills, completed roadmaps, plan |
| Settings | `/settings` | Account, Plan, Notifications, Privacy, Learning, Appearance, Permissions, Support — every setting really applies |

## 🛠️ Admin side

| Page | Route | Purpose |
|---|---|---|
| Admin Login | `/admin/login` | Separate admin sign-in, same lockout security, stricter session |
| Dashboard | `/admin` | Real stats, activity charts, roadmaps-by-type + task-completion donuts, recent activity, provider status with real Test |
| Users | `/admin/users` | Search, view drawer (profile, roadmap, progress, tasks), add / edit / activate-deactivate / delete |
| Roadmaps | `/admin/roadmaps` | Roadmap library management |
| Providers | `/admin/providers` | AI models: set keys (blank keeps the saved key), Test, Activate, add custom model |
| Reports | `/admin/reports` | Activity and usage reports, submission downloads |
| Settings | `/admin/settings` | Website, Notifications & Search, New User Defaults, Security & System, Admin Panel, Email + Google, Live Search — Save per box + Save all |

Every `/api/admin/*` endpoint requires an admin JWT, otherwise 403.
Provider key values are never shown or returned by any API.

---

## 🗄️ Database structure

One SQLite database, seeded on first start. Main relationships:

```mermaid
erDiagram
    USERS ||--o| PROFILES : has
    USERS ||--o{ CHAT_THREADS : owns
    CHAT_THREADS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ USER_ROADMAPS : follows
    ROADMAPS ||--o{ USER_ROADMAPS : assigned
    USER_ROADMAPS ||--o{ TASKS : "daily tasks"
    TASKS ||--o{ SUBMISSIONS : "assignment work"
    USERS ||--o{ PROGRESS : tracks
    USERS ||--o{ ACTIVITY : generates
    PROVIDERS ||--o{ CUSTOM_MODELS : "admin added"
```

| Table | Stores |
|---|---|
| `users` | Accounts (user + admin), plan, status |
| `profiles` | Goal, level, skills, interests, daily time, duration, language |
| `roadmaps` | Roadmap library (seeded + model-built roadmaps saved for reuse) |
| `user_roadmaps` | Each user's active roadmap |
| `tasks` | Daily tasks per roadmap day |
| `submissions` | Assignment submissions (file / picture / link) |
| `progress` | Completion, current day, streak |
| `chat_threads`, `chat_messages`, `chat_state` | Chat history and agent state |
| `providers`, `custom_models` | AI providers and admin-added models (keys encrypted) |
| `settings` | Site settings, integrations, live-search key (encrypted) |
| `login_attempts` | Login lockout counters |
| `password_resets`, `password_reset_requests` | Forgot-password email codes + cooldown |
| `search_cache` | Cached live-search results per topic |
| `activity` | Admin dashboard activity feed |

---

## 🎓 Our model & dataset

| Item | Detail |
|---|---|
| Base model | Qwen/Qwen3-1.7B (~3.4 GB, downloaded separately — not in this repo) |
| Trained adapter | `model/hunar-lora-1.7b-v6/` — LoRA adapter trained by us, carried in parts, assembled + sha256-verified on first run |
| Dataset | `dataset/` — dataset v6: train 49,997 · val 4,319 · test 4,312 · unseen 160; 119 trained categories, 8 held-out; English 78% / Roman Urdu 22% |
| Training | Unsloth QLoRA (r=16, alpha=32) on Kaggle GPU T4 x2 — 6,239/6,239 steps, final loss ~0.050 |
| Eval | Valid JSON 100% (n=37) · no invented links 100% (n=60) · has-all-keys 100% |
| Behaviour taught | Ask only for missing info, exact asked timeframe, roadmap updates + goal changes, copy exact links (never invent), answer general questions in the asked format |
| Serving | OpenAI-compatible server (`scripts/serve_hunar_model.py`), registered in Admin → Providers as **Hunar** (Qwen 3-1.7B) |

Real links never come from the model itself — the website live-searches
each day's topic at runtime (Tavily) and inserts the exact links. The same
live search answers real-time questions in chat, so answers stay current
instead of guessed.

---

## 🔐 Security

- **Login lockout** — tries left shown (3, 2, 1); the 4th wrong try locks
  login for 1 hour, on user and admin login alike
- **Session expiry** — idle sessions log out automatically (admin stricter
  than user); closing the tab ends the session; refresh keeps it
- **Encrypted secrets** — provider keys Fernet-encrypted in the DB, never
  shown back; a save updates only the provider actually entered
- **Safe by construction** — parameterized SQL (injection-tested), strict
  security headers, JWT auth, validated inputs on user, admin and server side

## ✅ Why it is built this way

| Principle | In practice |
|---|---|
| **Personal, not pre-built** | The model builds from goal + profile + timeframe + daily hours; the library is fallback only |
| **Real links, never invented** | Live search per topic; exact pages and videos, no homepages, no repeats |
| **Exact timeframe** | Ask 4 weeks, 6 weeks, 3 months — the roadmap is exactly that long |
| **Fast on repeat** | Exact same requirement is served from the database instantly |
| **Nothing fake** | Every button works; dashboard numbers are real; unconfigured features stay hidden |
| **Free tier only** | No paid services anywhere — training, hosting and search all run free |
| **Easy to extend** | A new AI model is added from the admin panel by pasting a key — no code change |

---

## 🚀 Run locally

```bash
# Backend (port 8000)
cd backend
cp .env.example .env        # set ADMIN_PASSWORD, FERNET_KEY, JWT_SECRET
./run.sh

# Frontend (port 5173) — in a second terminal
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — the frontend calls the API relatively (`/api`)
and Vite proxies it to the backend, so the browser stays on a single origin.
See `LOCAL_SETUP.md` for the full step-by-step guide, including running our
own model server.

| Env var | Purpose |
|---|---|
| `ADMIN_USERNAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` | First admin account, seeded on start |
| `FERNET_KEY` | Encrypts provider API keys stored in the DB — keep the same value everywhere the DB is read |
| `JWT_SECRET` | Signs session tokens — change it in production |

AI provider keys and the Tavily live-search key are entered in
**Admin → Providers / Settings**, never in code and never committed.

---

## 🔮 Future functionality — what can be added next

The project is built so new features slot in without redesigning what
already works. Planned directions for future versions:

| Area | Future functionality | Benefit |
|---|---|---|
| 🤖 Model | Larger **Hunar Pro (Qwen3-4B)** model, trained the same way | Deeper understanding and richer roadmap detail |
| 🤖 Model | **Roman Urdu replies** (understands Roman Urdu today, answers in English) | Full conversation in the user's own language |
| 🤖 Model | Bigger, continuously improved training dataset from real usage | Fewer mistakes, better answers for new fields |
| 🎙️ Voice | Voice-to-voice conversation with the agent | Hands-free questioning and roadmap updates |
| 📚 Learning | Adaptive roadmap — quiz scores reshape upcoming days automatically | Plan adjusts to actual progress, not just the calendar |
| 📚 Learning | Spaced-repetition revision days and skill assessments | Better retention, proof of learning |
| 🏆 Motivation | Certificates on roadmap completion, streaks and achievements | Visible reward for finishing |
| 👥 Community | Study groups, shared roadmaps and friendly leaderboards | Learning together instead of alone |
| 📱 Mobile | Installable PWA / native mobile app with push notifications | Daily task reminders even when the site is closed |
| 🔔 Notifications | Email / WhatsApp reminders for pending tasks | No missed day goes unnoticed |
| 💼 Careers | Live job-market data — in-demand skills shape new roadmaps | Roadmaps matched to real hiring demand |
| 🔗 Integrations | Calendar sync for daily study time, portfolio / GitHub linking | Study plan fits the user's real schedule |
| 🌍 Languages | More interface and answer languages | Reach beyond English and Roman Urdu |
| 📊 Admin | Deeper analytics — completion rates, popular goals, drop-off points | Data-driven improvement of the whole system |
| 💳 Plans | Premium plans with advanced models and priority generation | Sustainable hosting beyond free tiers |

---

<div align="center">

### 🎓 Hunar — *skill, direction, and a plan for every day.*

**One goal. One roadmap. One topic a day — until you arrive.** 🚀

</div>
