# Hunar Roadmap — chat-first roadmap agent

A simple, fast roadmap agent. The website opens on **Chat**. The user logs
in (or registers), completes their profile — by filling it in, or by letting
the agent ask questions in chat — and the agent builds a complete day-by-day
roadmap, shown on the Roadmap page.

**Roadmap library:** ~22 common roadmaps are pre-built and stored in the
database. When a user asks for one, the matching library roadmap is served
(customised to their profile) — no LLM call, no waiting, almost no tokens.
If the user wants a roadmap that is not in the library, it is built with the
LLM and **saved to the database** for reuse. Maximum output, minimum input.

**Chat-first:** everything (profile, roadmap, tasks, progress) is managed
through chat. Only Settings is a separate page.

## Stack

- Backend: **FastAPI + SQLite** (`backend/`) — one agent (Roadmap Agent),
  multi-provider LLM routing: Groq, Gemini and Claude built in, plus
  admin-added custom models via a generic OpenAI-compatible adapter
  (Kimi, DeepSeek, OpenRouter, OpenAI, Together, Mistral, xAI presets).
- Frontend: **React + Vite + Tailwind** (`frontend/`) — Lavender/Violet
  theme, light + dark mode, mobile app-like / desktop web-like.
- Custom **admin panel** (`/admin`) — Dashboard, Users, Roadmap Library,
  Providers, Reports, Settings. No generic admin framework, no LangChain
  panel (LangSmith Studio is developer debugging only; Agent Chat UI is
  only a chat screen).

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
single origin.

## Environment

| Var | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq key (env fallback when no Groq key is stored in the admin panel) — only used when a requested roadmap has no library match. Never hardcoded, never committed. Without it, unknown roadmaps return a clearly-labelled template (`status: "template"`). |
| `GEMINI_API_KEY` | Gemini key — env fallback when no Gemini key is stored in the admin panel. |
| `ANTHROPIC_API_KEY` | Claude key — env fallback when no Claude key is stored in the admin panel. |
| `FERNET_KEY` | Fernet key that encrypts provider API keys stored in the DB. **Set the same value in every environment that reads this database** — if it is missing or changes, stored keys cannot be decrypted. Generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. |
| `JWT_SECRET` | Secret for signing JWTs. Change it in production. |
| `ADMIN_EMAIL` | Email of the first admin. When a user registers or logs in with this email (case-insensitive), they are promoted to admin (`is_admin=true`) on that first login. Set it **before** the admin's first login, e.g. `ADMIN_EMAIL=admin@example.com ./run.sh`. |

## Providers

Chat and roadmap generation use the **active provider**, changeable from
the admin panel (`/admin/providers`) without a restart. Built in: **Groq**
(default `openai/gpt-oss-120b`), **Gemini** (`gemini-3.5-flash-lite`),
**Claude** (`claude-sonnet-4-5`). The admin can also add **custom models**
— any OpenAI-compatible API (Kimi, DeepSeek, OpenRouter, OpenAI, Together,
Mistral, xAI presets) — through a guided 3-step add flow (pick provider →
paste key → Fetch models → pick from the live list). Keys are stored
Fernet-encrypted and never returned by any API.

## Admin panel

- Admin login: `/admin/login` (separate from the user login).
- Admin pages: `/admin` (Dashboard), `/admin/users`, `/admin/roadmaps`
  (library CRUD — the key admin function), `/admin/providers` (Groq,
  Gemini, Claude + custom models: set keys, Test, Activate, change model,
  add custom models; the key value is **never** shown or returned),
  `/admin/reports`, `/admin/settings`.
- Every `/api/admin/*` endpoint requires a JWT with `is_admin=true`,
  otherwise 403.

## API (base `/api`)

Auth: `Authorization: Bearer <JWT>`.

- `GET /api/health`
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET/POST /api/profile`
- `POST /api/chat` → `{reply, stage, roadmap_ready, roadmap_slug, engaging_questions}`
- `GET /api/roadmaps`, `GET /api/roadmaps/{slug}`
- `POST /api/roadmap/generate` → `{status: "ready"|"template", roadmap}`
- `GET /api/roadmap`
- `GET /api/tasks/today`, `POST /api/tasks/{day}/done`, `POST /api/tasks/{day}/submit`
- `GET /api/progress`, `GET /api/reminders`
- Admin: `GET /api/admin/stats`, `GET/PATCH /api/admin/users[/...]`,
  `GET/POST/PUT/DELETE /api/admin/roadmaps[/...]`,
  `GET /api/admin/providers`, `POST /api/admin/providers/{slug}/key`,
  `POST /api/admin/providers/{slug}/activate`,
  `POST /api/admin/providers/{slug}/model`,
  `POST /api/admin/providers/{slug}/test`,
  `GET/POST/PUT/DELETE /api/admin/models[/...]`,
  `GET /api/admin/models/fetch`, `POST /api/admin/models/fetch`,
  `GET /api/admin/reports`, `GET /api/admin/activity`

## Roadmap library (22, seeded on first start)

Web Developer, Frontend Developer, Backend Developer, Full Stack Developer,
Python, JavaScript, Data Analyst, Data Scientist, Machine Learning,
AI Engineer, DevOps, AWS / Cloud, Cyber Security, Flutter, React Native,
UI/UX Designer, Digital Marketing, SQL, Java, C++, React, Node.js.

Week 1 of each roadmap has full day-level detail (what to learn, video,
links, assignment); later weeks have day titles + assignments.

## Codespaces

Open the repo in a Codespace — the devcontainer installs dependencies and
starts both servers automatically (`scripts/codespaces-start.sh`).
App: `https://<codespace>-5173.app.github.dev`
API: `https://<codespace>-8000.app.github.dev` (used only via the Vite proxy;
the browser stays on the 5173 origin).

Ports are private to the owner by default — set **5173 to Public** in the
Codespace Ports panel to share the link. To add a Groq key inside a
codespace: create `backend/.env` with `GROQ_API_KEY=...` and restart the
backend (`bash scripts/codespaces-start.sh`). Never commit a `.env` file.

## Free tier only

No paid services. The library-first design keeps LLM usage (and cost) near
zero for the common roadmaps.

## Update (Dec 2026)
- Final UI: user + admin, mobile + desktop, violet/lavender theme.
- Own model: Qwen3-1.7B base (~3.4 GB, downloaded separately) + Hunar LoRA adapter in `model/hunar-lora/` (~78 MB).
- Training dataset v4 + scripts in `dataset/` (train/val/test/unseen, make_dataset.py, full_train_v4.py).
- All-pages poster: `docs/all-pages-poster.jpg`
