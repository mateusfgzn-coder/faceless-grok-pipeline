"""Build SRT and ASS subtitle files from timed narration."""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

from pipeline.scenes import Scene


def _srt_timestamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _ass_timestamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def _wrap_caption(text: str, width: int = 38) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return "\n".join(textwrap.wrap(cleaned, width=width) or [cleaned])


def _ass_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", r"\N")
    )


def write_srt(items: list[tuple[Scene, float, float]], dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    for idx, (scene, start, end) in enumerate(items, start=1):
        caption = _wrap_caption(scene.narration)
        blocks.append(
            f"{idx}\n{_srt_timestamp(start)} --> {_srt_timestamp(end)}\n{caption}\n"
        )
    dest.write_text("\n".join(blocks) + "\n", encoding="utf-8")
    return dest


def write_ass(items: list[tuple[Scene, float, float]], dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,58,&H00F5F5F0,&H000000FF,&H00110E0E,&H80000000,0,0,0,0,100,100,0,0,1,4,2,2,70,70,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for scene, start, end in items:
        caption = _ass_escape(_wrap_caption(scene.narration))
        lines.append(
            f"Dialogue: 0,{_ass_timestamp(start)},{_ass_timestamp(end)},Default,,0,0,0,,{caption}"
        )
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest
