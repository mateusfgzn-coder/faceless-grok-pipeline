"""Shared settings and tiny .env loader (no extra dependency)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT / "output"
ENV_FILE = ROOT / ".env"

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
VIDEO_CRF = 20

DEFAULT_API_BASE = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"
DEFAULT_LANG = "en"

# Approximate speaking rate used to size offline audio.
WORDS_PER_MINUTE = 150


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=VALUE pairs from .env without overriding existing variables."""
    env_path = path or ENV_FILE
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def api_base() -> str:
    return os.environ.get("XAI_API_BASE", DEFAULT_API_BASE).rstrip("/")


def api_key() -> str | None:
    key = os.environ.get("XAI_API_KEY", "").strip()
    return key or None


def default_model() -> str:
    return os.environ.get("XAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
