# Learning Advisor Chatbot

A **local proof-of-concept** learning advisor: users chat to get video recommendations from a fixed catalog. Deterministic logic (filtering, constraints) lives in backend code; reasoning, ranking, and explanation are handled by an LLM.

## Architecture

| Layer | Tech | Role |
|-------|------|------|
| **Frontend** | React (Vite) | Chat UI only — no AI or recommendation logic |
| **Backend** | Python + FastAPI | Orchestration, catalog filtering, user state, LLM calls |
| **Catalog** | `backend/videos.json` | Single source of truth for all videos |
| **User state** | In-memory Python object | Goal, level, time budget, watched, too hard/easy |
| **LLM** | OpenAI-compatible API (e.g. Ollama) | Ranking, explanation, clarifying questions |

## Quick Start

### 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```

**Run backend (requires an LLM API key in `.env`):**

```bash
./run-backend.sh
# or:
cd backend && uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Gemini (default):** Set `GEMINI_API_KEY` in `.env`. Get a key at https://aistudio.google.com/apikey.

**Ollama (local):**

```bash
export LLM_BASE_URL=http://localhost:11434/v1
export LLM_MODEL=llama3.2
./run-backend.sh
```

**OpenAI:**

```bash
export OPENAI_API_KEY=sk-...
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_MODEL=gpt-4o-mini
./run-backend.sh
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies `/chat`, `/watched`, `/catalog`, and `/health` to the backend.

## Env (backend)

| Variable | Purpose |
|----------|---------|
| `GEMINI_API_KEY` | API key for Gemini (default LLM) |
| `OPENAI_API_KEY` | Alternative API key when using OpenAI-compatible API |
| `LLM_BASE_URL` | API base URL (default: Gemini OpenAI-compatible endpoint) |
| `LLM_MODEL` | Model name (default: `gemini-2.5-flash`) |

## API

- **`GET /health`** — Health check
- **`GET /catalog`** — Full video catalog
- **`POST /chat`** — `{"message": "..."}` → recommendation or clarifying question
- **`POST /watched`** — `{"video_id": "...", "action": "watched"|"too_hard"|"too_easy"}`

## Project Layout

```
backend/
  main.py       # FastAPI app, /chat, /watched
  catalog.py    # Load videos.json, filter candidates
  state.py      # In-memory user state, extract goal/level/time from messages
  llm.py        # Prompts, LLM call, response validation
  videos.json   # Video catalog
  requirements.txt

frontend/
  src/
    App.jsx     # Chat UI, send message, display recommendations, mark watched / too hard / too easy
    main.jsx
    index.css
  vite.config.js  # Proxy to backend
```

## Success Criteria

- All recommendations come from `videos.json`.
- LLM reasons only over candidates provided by the backend.
- App runs fully locally (mock or Ollama); optional cloud LLM via env.
- Clear split: backend = filtering & validation, LLM = ranking & explanation.
