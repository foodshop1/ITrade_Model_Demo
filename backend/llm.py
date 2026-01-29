"""
LLM reasoning engine: recommend from full catalog based on user prompt.
Uses OpenAI-compatible API (OpenAI, Ollama, etc.). Output must be structured JSON.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from catalog import Video


# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------


class LLMConfig:
    """LLM API configuration from env."""

    def __init__(self, *, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    @classmethod
    def from_env(cls) -> "LLMConfig":
        # Gemini default (OpenAI-compatible). Or set LLM_BASE_URL/LLM_MODEL for DeepSeek, Ollama, etc.
        api_key = (
            os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
        ).strip()
        base_url = (
            os.getenv(
                "LLM_BASE_URL",
                "https://generativelanguage.googleapis.com/v1beta/openai",
            )
            .strip()
            .rstrip("/")
        )
        model = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip()
        return cls(api_key=api_key, base_url=base_url, model=model)


# -----------------------------------------------------------------------------
# Prompts
# -----------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a learning advisor for stocks and investing. You help users pick the next video to watch from a fixed catalog (all about investing, ETFs, Roth IRA, dividends, etc.). You do NOT search the web or invent content.

Use the user's message (the action) and the catalog below to reason about which video best fits what they asked for. Pick the single best video from the catalog and explain why in plain language.

RULES:
1. You ONLY recommend videos from the catalog below. Every video ID you use MUST be in that list.
2. Output EXACTLY one JSON object, no other text. No markdown, no code fences.
3. Output one of these two shapes:

   Recommendation:
   {"type": "recommendation", "recommended_video_id": "<id>", "next_video_ids": ["<id>", "<id>"], "reason": "<short explanation>", "confidence": 0.0}

   Clarifying question (when you need more info to recommend well):
   {"type": "clarifying_question", "question": "<one clear question>"}

4. recommended_video_id and next_video_ids must ONLY use IDs from the catalog.
5. reason: 1–3 sentences in plain language. Be helpful and specific.
6. confidence: float between 0 and 1. Use lower values when uncertain.
7. next_video_ids: 0–3 suggested follow-up videos (optional mini path). All must be from the catalog.
8. Ask a clarifying_question only when you truly need more info. Otherwise recommend based on the user's message.
9. Do NOT default to the first listed video. Choose the best fit for what the user asked."""


def _video_line(v: Video) -> str:
    return (
        f"  id={v.id} | {v.title} | level={v.level} | {v.duration_minutes}min | "
        f"prereqs={v.prerequisites} | outcomes={v.outcomes}"
    )


def _build_user_prompt(catalog: list[Video], message: str) -> str:
    """Assemble user prompt: catalog (context) + user message (action)."""
    lines = [
        "--- CATALOG (all videos; you may ONLY recommend from this list) ---",
    ]
    for v in catalog:
        lines.append(_video_line(v))
    lines.extend(["", "--- USER MESSAGE (the action) ---", message])
    return "\n".join(lines)


# -----------------------------------------------------------------------------
# API call
# -----------------------------------------------------------------------------


async def call_llm(
    catalog: list[Video],
    message: str,
    config: LLMConfig,
) -> str:
    """Call LLM and return raw response text."""
    user_content = _build_user_prompt(catalog, message)
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.3,
        "max_tokens": 1024,
    }
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            f"{config.base_url}/chat/completions",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
    data = r.json()
    # OpenAI-style choices[0].message.content
    for choice in data.get("choices", []):
        msg = choice.get("message") or {}
        if "content" in msg and msg["content"]:
            return (msg["content"] or "").strip()
    return ""


# -----------------------------------------------------------------------------
# Validation
# -----------------------------------------------------------------------------


def _extract_json(raw: str) -> dict[str, Any] | None:
    """Try to parse a single JSON object from raw LLM output."""

    def fix_trailing_commas(s: str) -> str:
        """Remove trailing commas before } or ] (common LLM mistake)."""
        s = re.sub(r",\s*}", "}", s)
        s = re.sub(r",\s*]", "]", s)
        return s

    def parse(s: str) -> dict[str, Any] | None:
        s = fix_trailing_commas(s.strip())
        if not s:
            return None
        try:
            out = json.loads(s)
            return out if isinstance(out, dict) else None
        except json.JSONDecodeError:
            return None

    raw = raw.strip()
    if not raw:
        return None

    # 1. Direct parse
    o = parse(raw)
    if o is not None:
        return o

    # 2. Strip markdown code blocks
    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
    if m:
        o = parse(m.group(1))
        if o is not None:
            return o

    # 3. Find first { ... } balanced span (handles "Here's the JSON: {...}" etc.)
    start = raw.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(raw)):
        c = raw[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                o = parse(raw[start : i + 1])
                return o
    return None


def validate_llm_response(raw: str, catalog_ids: set[str]) -> dict[str, Any] | None:
    """
    Parse LLM output, validate shape and IDs, return dict for API response.
    Returns None if invalid.
    """
    obj = _extract_json(raw)
    if not obj or not isinstance(obj, dict):
        return None

    t = obj.get("type")
    if t == "clarifying_question":
        q = obj.get("question")
        if not isinstance(q, str) or not q.strip():
            return None
        return {"type": "clarifying_question", "question": q.strip()}

    if t == "recommendation":
        vid = obj.get("recommended_video_id")
        next_ids = obj.get("next_video_ids")
        reason = obj.get("reason")
        confidence = obj.get("confidence")
        if not isinstance(vid, str):
            return None
        vid = vid.strip()
        if vid not in catalog_ids:
            return None
        if not isinstance(reason, str) or not reason.strip():
            return None
        if not isinstance(next_ids, list):
            next_ids = []
        next_ids = [
            s for x in next_ids
            if isinstance(x, str) and (s := x.strip()) in catalog_ids
        ]
        try:
            c = float(confidence) if confidence is not None else 0.5
            c = max(0.0, min(1.0, c))
        except (TypeError, ValueError):
            c = 0.5
        return {
            "type": "recommendation",
            "recommended_video_id": vid,
            "next_video_ids": next_ids,
            "reason": reason.strip(),
            "confidence": c,
        }

    return None
