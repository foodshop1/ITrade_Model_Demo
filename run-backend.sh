#!/usr/bin/env bash
# Run backend (requires GEMINI_API_KEY or OPENAI_API_KEY in .env).
# Usage: ./run-backend.sh
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
[ -f "$ROOT/.venv/bin/activate" ] && . "$ROOT/.venv/bin/activate"
cd "$ROOT/backend"
exec python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
