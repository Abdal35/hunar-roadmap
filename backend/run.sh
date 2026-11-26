#!/bin/sh
# Start the hunar-roadmap backend on port 8000.
# The NO_PROXY prefix is required in this sandbox: the default no_proxy env
# var contains bracketed IPv6 literals that crash httpx.
cd "$(dirname "$0")" || exit 1
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
# Load .env if present (never commit a real .env)
if [ -f .env ]; then set -a; . ./.env; set +a; fi
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
