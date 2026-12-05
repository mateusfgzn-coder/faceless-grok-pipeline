"""Normalize a script into a list of scenes."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Scene:
    heading: str
    narration: str
    on_screen: str
    index: int = 0

    def label(self) -> str:
        return f"{self.index:02d}"


@dataclass
class VideoScript:
    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    scenes: list[Scene] = field(default_factory=list)
    language: str = "en"
    source: str = "api"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["scenes"] = [asdict(s) for s in self.scenes]
        return data


def _clean(text: Any, fallback: str = "") -> str:
    if text is None:
        return fallback
    value = re.sub(r"\s+", " ", str(text)).strip()
    return value or fallback


def _tags(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = re.split(r"[,;\n]", raw)
        return [p.strip().lstrip("#") for p in parts if p.strip()]
    if isinstance(raw, list):
        out: list[str] = []
        for item in raw:
            tag = _clean(item)
            if tag:
                out.append(tag.lstrip("#"))
        return out
    return []


def _scene_from_mapping(item: dict[str, Any], index: int) -> Scene:
    narration = _clean(
        item.get("narration")
        or item.get("voiceover")
        or item.get("voice_over")
        or item.get("text")
        or item.get("script")
    )
    heading = _clean(item.get("heading") or item.get("title") or item.get("name"))
    on_screen = _clean(item.get("on_screen") or item.get("onScreen") or item.get("slide"))
    if not heading:
        heading = _first_sentence(narration) or f"Scene {index}"
    if not on_screen:
        on_screen = heading
    if not narration:
        narration = on_screen or heading
    return Scene(heading=heading, narration=narration, on_screen=on_screen, index=index)


def _first_sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    match = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)
    sentence = match[0].strip()
    if len(sentence) > 60:
        sentence = sentence[:57].rstrip() + "..."
    return sentence


def _split_plain_text(text: str, max_sentences: int = 2) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paragraphs) >= 2:
        return paragraphs
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    if not sentences:
        return [text.strip()] if text.strip() else []
    chunks: list[str] = []
    buf: list[str] = []
    for sentence in sentences:
        buf.append(sentence)
        if len(buf) >= max_sentences:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        chunks.append(" ".join(buf))
    return chunks


def script_from_data(data: dict[str, Any], language: str = "en", source: str = "api") -> VideoScript:
    title = _clean(data.get("title"), "Untitled video")
    description = str(data.get("description") or title).strip()
    tags = _tags(data.get("tags"))
    raw_scenes = data.get("scenes")
    scenes: list[Scene] = []
    if isinstance(raw_scenes, list) and raw_scenes:
        for item in raw_scenes:
            if isinstance(item, str):
                item = {"narration": item}
            if isinstance(item, dict):
                scenes.append(_scene_from_mapping(item, len(scenes) + 1))
    else:
        body = _clean(data.get("script") or data.get("body") or data.get("narration"))
        for chunk in _split_plain_text(body):
            scenes.append(_scene_from_mapping({"narration": chunk}, len(scenes) + 1))
    if not scenes:
        raise ValueError("Script has no scenes or narration to split.")
    return VideoScript(
        title=title,
        description=description,
        tags=tags,
        scenes=scenes,
        language=language,
        source=source,
    )


def load_script_json(path: Path | str, language: str = "en", source: str = "file") -> VideoScript:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Script file must contain a JSON object: {path}")
    return script_from_data(payload, language=language, source=source)
