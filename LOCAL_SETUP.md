# Hunar Roadmap — Local Setup (VS Code)

Complete, up-to-date code — user side, admin panel, our trained model
(`model/hunar-lora-1.7b-v6/`) and dataset v6 (`dataset/`).

## First run

1. Unzip this folder and open it in VS Code.
2. **If you already ran an older version, delete `backend/hunar.db` first**
   (it holds the old test data). A fresh one is created + seeded on the
   first run, so the Day-1 fix and the new video/reading links apply cleanly.

## Backend (port 8000)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env` (do NOT commit it):

```
ADMIN_USERNAME=Admin
ADMIN_EMAIL=admin@hunar.app
ADMIN_PASSWORD=<your own admin password>
FERNET_KEY=<generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())">
```

Run it:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Frontend (port 5173) — in a second terminal

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The admin panel is at /admin/login — connect a model in
**Admin → Providers** (our own Hunar model server, or paste an API key →
Save → Test). Add the Tavily key in **Admin → Settings → Live Search** for
real-time links and answers.

## What is in this version

- The model builds each roadmap from goal + profile; it is saved to the
  DB and served instantly for the exact same requirement. The seeded
  library is fallback only.
- Every roadmap day has a topic video (YouTube, no duplicates, no channel
  links) and topic-specific reading links (specific pages, not homepages).
- Day 1 is never auto-completed; tasks and submissions persist on refresh.
- Chat heading stays fixed while chatting; History + New Chat together.
- Reminder popup only shows when you actually have a roadmap, and it no
  longer covers the chat Send button.
