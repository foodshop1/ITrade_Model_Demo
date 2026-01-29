"""
Learning Advisor Backend — FastAPI app.
Orchestrates chat, catalog, and LLM calls. LLM receives only user message + catalog.
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

from dotenv import load_dotenv

# Load .env from project root (parent of backend/) for API keys, etc.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from catalog import load_catalog, Video
from llm import call_llm, validate_llm_response, LLMConfig

# -----------------------------------------------------------------------------
# Load video catalog once at startup (single source of truth)
# -----------------------------------------------------------------------------
CATALOG_PATH = Path(__file__).parent / "videos.json"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load catalog on startup."""
    app.state.catalog = load_catalog(CATALOG_PATH)
    yield
    # No teardown needed (in-memory only)


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# API request/response models
# -----------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """User chat message."""
    message: str = Field(..., min_length=1)


# -----------------------------------------------------------------------------
# Endpoints
# -----------------------------------------------------------------------------


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "ok"}


@app.get("/catalog")
async def catalog():
    """Return full catalog (for reference; frontend may use for display)."""
    return {"videos": [v.model_dump() for v in app.state.catalog]}


@app.post("/chat")
async def chat(req: ChatRequest):
    """
    Send user message + full catalog to LLM. Validate response, return.
    """
    catalog_list: list[Video] = app.state.catalog

    try:
        config = LLMConfig.from_env()
        llm_raw = await call_llm(catalog_list, req.message, config)
    except Exception as e:
        err = str(e)
        if "429" in err:
            msg = (
                "Rate limit hit (429). Gemini has request/minute and daily quotas. "
                "Wait a few minutes and try again."
            )
        else:
            msg = f"LLM request failed: {err}. Check GEMINI_API_KEY, LLM_BASE_URL, LLM_MODEL."
        return {"type": "error", "message": msg}

    # Validate and parse (IDs must be in catalog)
    catalog_ids = {v.id for v in catalog_list}
    parsed = validate_llm_response(llm_raw, catalog_ids)
    if parsed is None:
        preview = (llm_raw or "")[:800]
        logger.warning(
            "LLM response parse failed. catalog_ids=%s raw_preview=%r",
            sorted(catalog_ids),
            preview + ("..." if len(llm_raw or "") > 800 else ""),
        )
        out = {
            "type": "error",
            "message": "Could not parse the advisor's response. Please try again.",
        }
        if os.getenv("DEBUG_LLM_PARSE", "").strip().lower() in ("1", "true", "yes"):
            out["debug_raw_preview"] = preview + ("..." if len(llm_raw or "") > 800 else "")
        return out

    return parsed


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
