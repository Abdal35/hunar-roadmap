# hunar-roadmap — backend

FastAPI + SQLite backend for the chat-first roadmap agent. One agent
(Roadmap Agent) guides the user through profile questions in chat and
builds a personal roadmap. No Docker, no Postgres.

## Run

```bash
cp .env.example .env        # then fill in GROQ_API_KEY / JWT_SECRET
./run.sh                    # uvicorn on http://127.0.0.1:8000
```

Or directly:

```bash
NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1 \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The `NO_PROXY` prefix is required in this sandbox: the default `no_proxy`
env var contains bracketed IPv6 literals that crash httpx. All egress goes
through the proxy; direct connections fail.

Python 3.12. Install deps: `.venv/bin/pip install -r requirements.txt`

## Environment

| Var | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq API key, used only for generating roadmaps that have no library match. Never hardcoded, never printed, never written to a file. |
| `JWT_SECRET` | Secret for signing JWTs. Change from the default in production. |
| `ADMIN_EMAIL` | Email of the first admin. When a user registers or logs in with this email (case-insensitive), they are promoted to admin (`is_admin=true`) on that first login. Set it before the admin's first login, e.g. `ADMIN_EMAIL=admin@example.com ./run.sh`. |

## API

Base `/api`. Auth: `Authorization: Bearer <JWT>`.

- `GET /api/health` → `{"ok": true}`
- `POST /api/auth/register` `{name, email, password}` → `{token, user}` (400 if email exists)
- `POST /api/auth/login` → `{token, user}` (401 on bad creds or deactivated account)
- `GET /api/auth/me`
- `GET/POST /api/profile`
- `POST /api/chat` `{message}` → `{reply, stage, roadmap_ready, roadmap_slug, engaging_questions}`
- `GET /api/roadmaps`, `GET /api/roadmaps/{slug}`
- `POST /api/roadmap/generate` `{goal?}` → `{status: "ready"|"template", roadmap}`
- `GET /api/roadmap`
- `GET /api/tasks/today`, `POST /api/tasks/{day}/done`, `POST /api/tasks/{day}/submit`
- `GET /api/progress`, `GET /api/reminders`

### Roadmap generation

1. Library match first (fuzzy on slug/title, e.g. "web developer" → `web-developer`) — fast, no LLM.
2. If no match and `GROQ_API_KEY` is set, one Groq call (`openai/gpt-oss-120b`) for a structured JSON roadmap, saved for reuse.
3. If no match and no key, a clearly-labelled generic template roadmap is returned (`status: "template"`, `template: true`) — never faked as AI-generated.

Week 1 of every generated roadmap has full day-level detail; later weeks have day titles + assignments (`detail: false`). Video/link URLs are real public URLs only where certain (MDN, W3Schools, freeCodeCamp, Traversy Media YouTube); otherwise `url: null`.

On startup the 22 library roadmaps are seeded if the table is empty.

## Admin panel API

Custom admin API — LangChain/LangGraph ship no readymade user-facing admin
panel (LangSmith Studio is developer debugging only; Agent Chat UI is only
a chat screen). Every `/api/admin/*` endpoint requires a JWT with
`is_admin=true`, else 403. The JWT payload includes `is_admin`.

- `GET /api/admin/stats` — totals, library size, generations, submissions today, active users (7d), recent activity, today's progress
- `GET /api/admin/users`, `GET /api/admin/users/{id}`, `PATCH /api/admin/users/{id}` `{is_active}` (active toggle; deactivated users get 401 on login)
- `GET /api/admin/roadmaps`, `GET /api/admin/roadmaps/{slug}`, `POST /api/admin/roadmaps`, `PUT /api/admin/roadmaps/{slug}`, `DELETE /api/admin/roadmaps/{slug}` (deleting detaches users' current roadmap)
- `GET /api/admin/providers` → `{provider: "groq", model, key_set}` — never returns the key value
- `POST /api/admin/providers/test` — one tiny live Groq call; `{ok, latency_ms}` or `{ok:false, error}` (`"GROQ_API_KEY not set"` when no key)
- `GET /api/admin/reports?date=YYYY-MM-DD` — per-user daily progress, generations, submissions
- `GET /api/admin/activity` — latest 50 activity entries

Activity is tracked in the `activity` table (register, roadmap generated/served, task done, task submitted) and each roadmap's `times_used` counts every generate/serve, including library serves.

## Data

SQLite file `backend/hunar.db` (created on startup, gitignored). Tables:
`users` (with `is_admin`, `is_active`), `profiles`, `chat_state`,
`roadmaps` (with `times_used`), `user_roadmaps`, `tasks`, `submissions`,
`progress`, `activity`.
