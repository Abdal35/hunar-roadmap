#!/bin/bash
# Codespaces setup: install backend + frontend dependencies.
# Runs once on codespace creation (devcontainer postCreateCommand).
set -e
cd "$(dirname "$0")/.." || exit 1

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
fi
backend/.venv/bin/pip install -q -r backend/requirements.txt

cd frontend
npm install --no-audit --no-fund
echo "Setup done."
