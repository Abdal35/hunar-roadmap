"""hunar-roadmap backend — FastAPI + SQLite. Chat-first roadmap agent."""
import os

from dotenv import load_dotenv

# Load backend/.env (ADMIN_PASSWORD / ADMIN_USERNAME / ADMIN_EMAIL,
# FERNET_KEY, provider keys) before any module reads the environment.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import seed_admin
from .db import init_db
from .routers import admin, auth, chat, profile, progress, roadmaps, tasks
from .seed import seed_library

app = FastAPI(title="hunar-roadmap", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    seed_library()
    seed_admin()


@app.get("/api/health")
def health():
    return {"ok": True}


app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(chat.router)
app.include_router(roadmaps.router)
app.include_router(tasks.router)
app.include_router(progress.router)
app.include_router(admin.router)
