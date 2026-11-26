"""hunar-roadmap backend — FastAPI + SQLite. Chat-first roadmap agent."""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
