"""Write a YouTube upload pack (title, description, tags) as JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.scenes import VideoScript


def build_metadata(
    script: VideoScript,
    video_path: Path,
    *,
    topic: str | None = None,
    model: str | None = None,
    tts_provider: str | None = None,
    duration: float | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": script.title,
        "description": script.description,
        "tags": script.tags,
        "categoryId": "27",
        "privacyStatus": "private",
        "defaultLanguage": "pt" if script.language.lower().startswith("pt") else "en",
        "videoFile": video_path.name,
        "language": script.language,
        "scriptSource": script.source,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sceneCount": len(script.scenes),
    }
    if topic:
        payload["topic"] = topic
    if model:
        payload["model"] = model
    if tts_provider:
        payload["ttsProvider"] = tts_provider
    if duration is not None:
        payload["durationSeconds"] = round(duration, 2)
    return payload


def write_metadata(data: dict[str, Any], dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest
