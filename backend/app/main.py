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


@app.middleware("http")
async def security_headers(request, call_next):
    """Strict security headers on every response: no framing (clickjacking),
    no MIME sniffing, no referrer leakage, and a tight content policy."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
    # Google Identity Services (sign-in button) needs its script, iframe,
    # style and connect origins allowed, otherwise the button never renders.
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: https:; "
        "style-src 'self' 'unsafe-inline' https://accounts.google.com; "
        "script-src 'self' https://accounts.google.com; "
        "frame-src https://accounts.google.com; "
        "connect-src 'self' https://accounts.google.com; "
        "frame-ancestors 'none'; base-uri 'self'")
    return response


@app.on_event("startup")
def startup():
    init_db()
    seed_library()
    seed_admin()
    try:
        from .db import connect
        from .providers import ensure_hf_hunar_model, ensure_local_hunar_model
        _c = connect()
        ensure_local_hunar_model(_c)
        # Auto-connect the trained Hunar model on Hugging Face so the
        # website opens with it already connected (and active when no
        # other usable provider was chosen by the admin).
        ensure_hf_hunar_model(_c)
        _c.close()
    except Exception:
        pass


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


# ---- Single-port serving (free hosts / Replit) ----
# When the frontend build exists (frontend/dist), serve it from this same
# FastAPI app so the whole app runs on ONE port: the frontend already calls
# the API relatively (fetch('/api' + path)), so no frontend change and no
# CORS issue. This is ONLY active when frontend/dist/index.html exists —
# local dev and the Codespace use the Vite dev server on 5173, where dist
# is absent or stale, so the backend never serves the frontend there. All
# API routers are registered above, so /api/... always wins; this catch-all
# only handles paths no API route matched.
from pathlib import Path  # noqa: E402

from fastapi.responses import FileResponse, JSONResponse  # noqa: E402

_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
_INDEX = _DIST / "index.html"

if _INDEX.is_file():

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
    def serve_spa(full_path: str):
        # Never intercept the API: an unmatched /api/... path is a real 404.
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        # Serve a real built file when the path matches one (JS/CSS/images).
        candidate = (_DIST / full_path).resolve()
        try:
            candidate.relative_to(_DIST.resolve())
        except ValueError:
            # Path escapes dist (e.g. "..") — fall back to the SPA shell.
            return FileResponse(_INDEX)
        if candidate.is_file():
            return FileResponse(candidate)
        # Anything else is an SPA route (/, /login, /roadmap, ...) — serve
        # the built shell and let React Router render the page.
        return FileResponse(_INDEX)
