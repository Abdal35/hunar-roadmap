#!/bin/bash
# Codespaces start: (re)start the backend and the frontend.
# Runs on every codespace start (devcontainer postStartCommand). Idempotent.
# The frontend calls the API relatively (/api) and Vite proxies it to
# localhost:8000 inside the codespace, so the browser stays on a single
# origin (the 5173 port) and never needs a separate forwarding
# authorization for the 8000 port.
cd "$(dirname "$0")/.." || exit 1

export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1

pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "vite --port 5173" 2>/dev/null || true
sleep 1

if [ ! -x backend/.venv/bin/uvicorn ]; then
  bash scripts/codespaces-setup.sh
fi

# Backend loads backend/.env if present (GROQ_API_KEY / JWT_SECRET /
# ADMIN_EMAIL). No .env is committed; add the Groq key inside the
# codespace to enable LLM generation for roadmaps outside the library.
(cd backend && nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 >/tmp/hunar-roadmap-backend.log 2>&1 &)
(cd frontend && nohup npm run dev >/tmp/hunar-roadmap-frontend.log 2>&1 &)

if [ -n "$CODESPACE_NAME" ] && [ -n "$GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN" ]; then
  APP_URL="https://${CODESPACE_NAME}-5173.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
else
  APP_URL="http://localhost:5173"
fi
echo "Hunar Roadmap is starting."
echo "  App: $APP_URL"
echo "  API: http://localhost:8000"
echo "  Admin login: $APP_URL/admin/login"
echo "  (Ports are private to you by default; set 5173 to Public in the Ports panel to share the link.)"
