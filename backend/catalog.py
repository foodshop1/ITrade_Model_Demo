"""
Video catalog: load from JSON. No filtering.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class Video(BaseModel):
    """Single video in the catalog."""

    id: str
    title: str
    level: str  # beginner | intermediate | advanced
    duration_minutes: int = Field(..., ge=1)
    prerequisites: list[str] = Field(default_factory=list)
    outcomes: list[str] = Field(default_factory=list)
    url: str = ""  # optional link to watch (e.g. YouTube)


def load_catalog(path: Path) -> list[Video]:
    """Load and parse videos.json. Raises if invalid."""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    return [Video.model_validate(v) for v in data]
