#!/bin/bash
# Single-port start: run the whole hunar-roadmap app (backend + built
# frontend) on ONE port, for free hosts that expose a single port
# (e.g. Replit). Idempotent: backend deps are installed only when missing
# and the frontend is built only when frontend/dist is missing, so a
# rebuild is not forced on every start.
# No secret is required to start: the backend seeds the library + admin
# on startup, and a missing provider key just means canned replies.
set -e
cd "$(dirname "$0")/.." || exit 1

export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
PORT="${PORT:-8000}"

# --- Backend deps (into backend/.venv when possible) ---
if [ ! -x backend/.venv/bin/uvicorn ]; then
  if python3 -m venv backend/.venv 2>/dev/null; then
    backend/.venv/bin/pip install -q -r backend/requirements.txt
  else
    # Fallback: no venv support — install into the user site-packages.
    python3 -m pip install -q --user -r backend/requirements.txt
  fi
fi

# --- Frontend build (only when the built output is missing) ---
if [ ! -f frontend/dist/index.html ]; then
  (cd frontend && npm install && npm run build)
fi

# --- Serve everything on one port ---
echo "Hunar Roadmap is starting on port $PORT (single-port mode)."
echo "  App: http://localhost:$PORT"
echo "  Admin login: http://localhost:$PORT/admin/login"
cd backend
if [ -x .venv/bin/uvicorn ]; then
  exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
else
  exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
fi
