# Hunar Roadmap — Chat-First AI Career Coach

![Hunar Roadmap project poster](docs/project-poster.jpg)

<p align="center">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img alt="Vite" src="https://img.shields.io/badge/Vite-6-646CFF?style=for-the-badge&logo=vite&logoColor=white" />
  <img alt="Tailwind CSS" src="https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Python-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
  <img alt="Qwen3" src="https://img.shields.io/badge/Qwen3--1.7B-LoRA_Fine--tuned-7C3AED?style=for-the-badge" />
  <img alt="Groq" src="https://img.shields.io/badge/Groq-LLM_API-F55036?style=for-the-badge" />
  <img alt="Gemini" src="https://img.shields.io/badge/Gemini-LLM_API-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" />
  <img alt="Claude" src="https://img.shields.io/badge/Claude-LLM_API-D97757?style=for-the-badge" />
  <img alt="Tavily" src="https://img.shields.io/badge/Tavily-Live_Search-111827?style=for-the-badge" />
  <img alt="JWT" src="https://img.shields.io/badge/JWT-Auth-000000?style=for-the-badge&logo=jsonwebtokens&logoColor=white" />
</p>

<p align="center"><b>Chat-first AI career coach</b> — tell it your goal, get a complete day-by-day learning roadmap with real study links, video lectures, assignments and daily progress tracking.</p>

Hunar Roadmap is a chat-first career-coach web app. The website opens on
**Chat**. The user logs in (or registers), completes their profile — by
filling it in themselves, or by letting the agent ask questions in chat —
and the agent builds a complete day-by-day roadmap for their goal, shown on
the Roadmap page with daily topics, study material, video lectures and
assignments.

**Roadmap library:** ~22 common roadmaps are pre-built and stored in the
database. When a user asks for one, the matching library roadmap is served
(customised to their profile) — no LLM call, no waiting, almost no tokens.
If the user wants a roadmap that is not in the library, it is built with the
LLM and **saved to the database** for reuse. Maximum output, minimum input.

**Chat-first rule:** everything (profile, roadmap, tasks, progress) is
managed through chat. Only Settings is a separate management page.

## How it works — in simple words

1. **You open the website** and land straight on the Chat page, like a
   messaging app. No complicated menus to learn.
2. **You log in** (or create an account in seconds). Google sign-in and
   forgot-password by email code are built in.
3. **You tell Hunar your goal** — for example "I want to become a Web
   Developer in 3 months, I can study 2 hours a day". If anything is
   missing, the agent asks you simple questions in chat, the same way a
   human counsellor would.
4. **Hunar checks its roadmap library first.** Around 22 common roadmaps
   are already prepared and stored in the database, so most users get
   their roadmap instantly — no waiting and almost no AI cost. The
   roadmap is adjusted to your level, timeframe and daily study time.
5. **If your roadmap is not in the library**, the AI model builds a brand
   new one for exactly the timeframe you asked for, and it is saved in
   the database so the next user with the same goal gets it instantly.
6. **Every day has one clear topic** with: what you will learn, a video
   lecture link, study material links (exact topic pages found by live
   web search — never a homepage), and a small assignment.
7. **You study, submit your assignment** (file, picture or link) and mark
   the day done. Your progress, streak and daily report update
   automatically, and a gentle reminder appears if a task is pending.
8. **An admin panel** runs the whole system behind the scenes: users,
   roadmap library, AI providers and keys, reports and every website
   setting — all manageable from mobile or desktop.

### Flow diagram

```mermaid
flowchart TD
    A["User opens website, Chat page"] --> B{"Logged in?"}
    B -- No --> C["Login / Register"]
    C --> D{"Profile complete?"}
    B -- Yes --> D
    D -- No --> E["Fill profile yourself<br/>OR agent questions in chat"]
    E --> F["User asks for a roadmap<br/>goal + timeframe + daily hours"]
    D -- Yes --> F
    F --> G{"Roadmap in library?"}
    G -- Yes --> H["Serve library roadmap<br/>customised to profile<br/>no LLM call, fast, near-zero tokens"]
    G -- No --> I["Generate with active LLM<br/>exact asked timeframe"]
    I --> J["Live-search each day topic<br/>exact page + video links"]
    J --> K["Save new roadmap to DB<br/>for reuse"]
    H --> L["Roadmap page: week by week,<br/>one topic per day"]
    K --> L
    L --> M["Daily task, submit assignment,<br/>progress + daily report"]
    M --> N{"Task pending?"}
    N -- Yes --> O["Reminder popup + header bar"]
    N -- No --> P["Continue next day"]
```

---

## What we built

| Area | What it does |
|---|---|
| **Chat agent** | Answers career/roadmap questions, questions the user about goal + profile, generates a roadmap fitted to timeframe and daily study hours (one topic per day) |
| **Roadmap library** | 22 pre-built roadmaps in the DB, served matched + customised; new LLM roadmaps are saved for reuse |
| **Daily tasks** | Today's task, mark done, submit assignment (file / picture / link), pending-task reminder popup + header bar |
| **Progress & report** | Day X of Y, completion %, streak, daily report table |
| **Own trained model** | Qwen3-1.7B base (~3.4 GB, downloaded separately) fine-tuned with a Hunar LoRA adapter (`model/hunar-lora-1.7b-v5/`, carried in parts and assembled on first run) on our own dataset v5 (`dataset/`) |
| **Live search** | Tavily per-topic live search at generation time so every day links to the exact topic page / video, never a homepage or channel |
| **Multi-provider LLM** | Groq, Gemini, Claude built in + admin-added custom OpenAI-compatible models (incl. our own Hunar Model) |
| **Admin panel** | Dashboard with real charts, Users CRUD, Roadmap Library, Providers, Reports, full Settings |
| **Security** | Login lockout (tries left, 4th wrong try locks 1 hour), parameterized SQL, security headers, Fernet-encrypted provider keys, JWT auth |
| **Auth extras** | Forgot password via 6-digit email code, Sign in with Google (shown only when configured — no dead buttons) |

## Why it is built this way

| Principle | What it means in practice |
|---|---|
| **Fast for the user** | Library roadmaps are served from the database in milliseconds; the AI is only called when a roadmap truly does not exist yet |
| **Low cost / fewer tokens** | Maximum output from minimum input — common roadmaps are reused and customised instead of regenerated for every user |
| **Real links, never invented** | Study and video links come from live web search at generation time and point to the exact topic page or video; the model copies links, it does not make them up |
| **Exact timeframe** | Ask for 4 weeks, 6 weeks, 3 months — the roadmap is built and rescaled to exactly that duration, in English or Roman Urdu |
| **Nothing fake** | Every button works, every number on dashboards is computed from real data, and unconfigured features are hidden instead of shown dead |
| **Secure by default** | Login lockout with tries left, encrypted provider keys that are never shown back, parameterized SQL, strict security headers |
| **Premium on both screens** | Mobile feels like an app (bottom bar, side drawer); desktop feels like a website (slim icon rail); same violet/lavender theme in light and dark mode |
| **Easy to extend** | A new AI model is added from the admin panel by pasting a key — no code change, no restart |

## User side

| Page | Route | Purpose |
|---|---|---|
| Home / Chat | `/` | Welcome, suggested roadmap chips, chat with the agent, voice mic (Urdu → Roman Urdu, English → English), upload, model switcher (admin-configured models only), chat history drawer |
| Login | `/login` | User sign-in (lockout with tries left), Google sign-in when configured |
| Register | `/register` | Create account (empty form, no example data) |
| Forgot Password | `/forgot-password` | 6-digit email code → set a new password |
| Edit Profile | `/profile/complete` | Complete profile yourself, or "Let Hunar ask me in chat" |
| Roadmap | `/roadmap` | Week-by-week, day-by-day plan; day detail: what you'll learn → video lecture → study resources → assignment → submit |
| Tasks & Report | `/tasks` | Today's tasks, daily report, progress |
| Profile | `/profile` | Goal, summary, interests, level & skills, learning, completed roadmaps, plan |
| Settings | `/settings` | Account, Plan, Notifications, Privacy, Learning, Appearance, Permissions, Support — every box with real state + action |

Mobile is app-like (bottom icon bar, side drawer); desktop is website-like
(slim icon rail). Violet `#7C3AED` + soft lavender `#EDE9FE` theme, light and
dark mode, fully responsive.

## Admin side

| Page | Route | Purpose |
|---|---|---|
| Admin Login | `/admin/login` | Separate admin sign-in (same lockout security) |
| Dashboard | `/admin` | Real stats with trend pills, roadmap-activity chart (7/30 days), roadmaps-by-type + task-completion donuts, recent activity, most-used roadmap, provider status with real Test |
| Users | `/admin/users` | Search, View drawer (profile, roadmap, progress, tasks), Add / Edit / Activate-Deactivate / Delete |
| Roadmaps | `/admin/roadmaps` | Roadmap library CRUD |
| Providers | `/admin/providers` | Groq / Gemini / Claude + custom models: set keys (blank keeps saved key), Test, Activate, change model, add custom model |
| Reports | `/admin/reports` | Activity and usage reports |
| Settings | `/admin/settings` | Website (user side), Notifications & Search (Tavily), New User Defaults, Security & System, Admin Panel, Email + Google, Live Search — Save per box + Save all in header |

Admin identity sits at the bottom of the side menu; clicking it opens
Back to user app + Log out. Every `/api/admin/*` endpoint requires a JWT
with `is_admin=true`, otherwise 403. Provider key values are never shown
or returned by any API.

## Frontend

| Item | Detail |
|---|---|
| Framework | React 19 + Vite 6 |
| Routing | React Router 7 |
| Styling | Tailwind CSS v4, violet/lavender theme, light + dark mode |
| Layout | Desktop slim icon rail; mobile bottom icon bar + lavender side drawer |
| Pages | 9 user pages + 7 admin pages (tables above) |
| API access | Relative `/api` calls; Vite proxies to the backend (single origin) |

## Backend

| Item | Detail |
|---|---|
| Framework | FastAPI + Uvicorn (Python) |
| Database | SQLite (single file, seeded on first start) |
| Auth | JWT (PyJWT), login lockout, email reset codes, Google token verification |
| LLM routing | `app/llm.py` — active provider (Groq / Gemini / Claude / custom OpenAI-compatible), switchable from admin panel without restart |
| Roadmap engine | Library match (TF-IDF ML matcher) → customise → LLM generate → save; timeframe parser (English + Roman Urdu) rescales to the exact asked duration |
| Live search | `app/search.py` — Tavily per day-topic, cached in DB, curated-pool fallback, never breaks generation |
| Secrets | Provider keys Fernet-encrypted in DB (`app/crypto.py`); blank save keeps the saved key |

### Database tables

| Table | Stores |
|---|---|
| `users` | Accounts (user + admin), plan, status |
| `profiles` | Goal, level, skills, interests, daily time, duration, language |
| `roadmaps` | Roadmap library (pre-built + saved generated roadmaps) |
| `user_roadmaps` | Each user's active roadmap |
| `tasks` | Daily tasks per roadmap day |
| `progress` | Completion / streak tracking |
| `submissions` | Assignment submissions (file / picture / link) |
| `chat_threads`, `chat_messages`, `chat_state` | Chat history and agent state |
| `providers`, `custom_models` | LLM providers and admin-added models (keys encrypted) |
| `settings` | Site settings, integrations, Tavily key (encrypted) |
| `login_attempts` | Login lockout counters |
| `password_resets` | Forgot-password email codes |
| `search_cache` | Cached Tavily results per topic |
| `activity` | Admin dashboard activity feed |

## Technologies used

| Layer | Technologies |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS v4, React Router |
| Backend | FastAPI, Uvicorn, SQLite, PyJWT, httpx, cryptography (Fernet) |
| AI / ML | Qwen3-1.7B + LoRA fine-tuning (Unsloth, QLoRA), TF-IDF roadmap matcher, Groq / Gemini / Claude APIs, Tavily live search |
| Training | Google Colab (T4 GPU), own dataset v5 (train 5,967, val 749, test 748, unseen 80; training script `dataset/full_train_v5_dual.py`) |
| Hosting / Dev | GitHub Codespaces (app + API + model server), GitHub repo |

## Architecture diagram

```mermaid
flowchart TB
    subgraph Client["User / Admin browser"]
        UI["React + Vite frontend<br/>User side + Admin panel"]
    end
    subgraph Server["Backend (FastAPI)"]
        API["REST API /api"]
        AGENT["Roadmap Agent<br/>chat + questioning"]
        ENGINE["Roadmap engine<br/>library match, customise, generate, save"]
        SEARCH["Live search<br/>Tavily per topic"]
        ROUTER["LLM router<br/>active provider"]
    end
    DB[("SQLite database<br/>users, profiles, roadmaps<br/>tasks, progress, settings")]
    subgraph Models["LLM providers"]
        GROQ["Groq"]
        GEMINI["Gemini"]
        CLAUDE["Claude"]
        HUNAR["Hunar Model<br/>Qwen3-1.7B + LoRA adapter"]
    end
    TAVILY["Tavily API"]
    UI -->|"/api (Vite proxy)"| API
    API --> AGENT
    API --> ENGINE
    ENGINE --> SEARCH
    SEARCH --> TAVILY
    AGENT --> ROUTER
    ENGINE --> ROUTER
    ROUTER --> GROQ
    ROUTER --> GEMINI
    ROUTER --> CLAUDE
    ROUTER --> HUNAR
    API <--> DB
    ENGINE <--> DB
```

## Model & dataset

| Item | Detail |
|---|---|
| Base model | Qwen/Qwen3-1.7B (~3.4 GB, downloaded separately — not in this repo) |
| Trained adapter | `model/hunar-lora-1.7b-v5/` — Hunar LoRA adapter trained by us on dataset v5 (parts assembled + sha256-verified on first run) |
| Training | Unsloth QLoRA (r=16, alpha=32) on Google Colab T4; checkpoint-1300/1300, unseen valid JSON 95%, no invented links 100%, behaviour 10/10 |
| Dataset | dataset v5 (train 5,967, val 749, test 748, unseen 80); training script `dataset/full_train_v5_dual.py` |
| Behaviour taught | Ask when info is missing, warn on unrealistic timelines, always the exact asked timeframe, copy exact specific links (never invent, never homepage/channel) |
| Serving | OpenAI-compatible server; registered in Admin, Providers as a custom model ("Hunar", model "Qwen 3-1.7B") |

Real links cannot come from the model itself — the website live-searches
each day's topic at runtime and the model copies those exact links.

## Roadmap library (22, seeded on first start)

Web Developer, Frontend Developer, Backend Developer, Full Stack Developer,
Python, JavaScript, Data Analyst, Data Scientist, Machine Learning,
AI Engineer, DevOps, AWS / Cloud, Cyber Security, Flutter, React Native,
UI/UX Designer, Digital Marketing, SQL, Java, C++, React, Node.js.

Every week/day has a different heading, material, video tutorial and
assignment matched to its topic — no repeats.

## Run locally

```bash
# Backend (port 8000)
cd backend
cp .env.example .env        # fill in GROQ_API_KEY / JWT_SECRET / ADMIN_EMAIL
./run.sh

# Frontend (port 5173) — in a second terminal
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The frontend calls the API relatively (`/api`)
and Vite proxies it to `http://localhost:8000`, so the browser stays on a
single origin. See `LOCAL_SETUP.md` for the full step-by-step guide.

## Environment

| Var | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq key (env fallback when no Groq key is stored in the admin panel). Never hardcoded, never committed. Without it, unknown roadmaps return a clearly-labelled template. |
| `GEMINI_API_KEY` | Gemini key — env fallback when no Gemini key is stored in the admin panel. |
| `ANTHROPIC_API_KEY` | Claude key — env fallback when no Claude key is stored in the admin panel. |
| `FERNET_KEY` | Fernet key that encrypts provider API keys stored in the DB. Set the same value in every environment that reads this database. |
| `JWT_SECRET` | Secret for signing JWTs. Change it in production. |
| `ADMIN_EMAIL` | Email of the first admin; promoted to admin on first login. Set it before the admin's first login. |

## Providers

Chat and roadmap generation use the **active provider**, changeable from
the admin panel (`/admin/providers`) without a restart. Built in: **Groq**
(default `openai/gpt-oss-120b`), **Gemini** (`gemini-3.5-flash-lite`),
**Claude** (`claude-sonnet-4-5`). The admin can also add **custom models**
— any OpenAI-compatible API (Kimi, DeepSeek, OpenRouter, OpenAI, Together,
Mistral, xAI presets, and our own Hunar Model). Keys are stored
Fernet-encrypted and never returned by any API. A save updates only the
provider actually entered; blank keeps the saved key.

## API (base `/api`)

Auth: `Authorization: Bearer <JWT>`.

- `GET /api/health`
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET/POST /api/profile`
- `POST /api/chat`
- `GET /api/roadmaps`, `GET /api/roadmaps/{slug}`
- `POST /api/roadmap/generate`, `GET /api/roadmap`
- `GET /api/tasks/today`, `POST /api/tasks/{day}/done`, `POST /api/tasks/{day}/submit`
- `GET /api/progress`, `GET /api/reminders`
- Admin: `GET /api/admin/stats`, users / roadmaps CRUD,
  providers key/activate/model/test, custom models CRUD + fetch,
  `GET /api/admin/reports`, `GET /api/admin/activity`

## Codespaces

Open the repo in a Codespace — dependencies install and both servers start
automatically (`scripts/codespaces-start.sh`).
App: `https://<codespace>-5173.app.github.dev`
API: `https://<codespace>-8000.app.github.dev` (used only via the Vite proxy).

Ports are private by default — set **5173 to Public** in the Codespace
Ports panel to share the link. Never commit a `.env` file.

## Free tier only

No paid services. The library-first design keeps LLM usage (and cost) near
zero for the common roadmaps.
