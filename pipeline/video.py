"""Assemble vertical MP4 clips with FFmpeg and burn in subtitles."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pipeline.config import VIDEO_CRF, VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH


def require_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError(
            "ffmpeg was not found on PATH. Install FFmpeg and try again."
        )
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe was not found on PATH. It usually ships with FFmpeg.")
    return path


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(err[-2000:] or f"Command failed: {' '.join(cmd)}")


def render_scene_clip(slide: Path, audio: Path, dest: Path, duration: float) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    length = max(0.8, duration)
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-framerate",
        str(VIDEO_FPS),
        "-i",
        str(slide),
        "-i",
        str(audio),
        "-t",
        f"{length:.3f}",
        "-vf",
        f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={VIDEO_WIDTH}:{VIDEO_HEIGHT}:(ow-iw)/2:(oh-ih)/2,fps={VIDEO_FPS},format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(VIDEO_CRF),
        "-tune",
        "stillimage",
        "-g",
        str(VIDEO_FPS),
        "-keyint_min",
        str(VIDEO_FPS),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ac",
        "2",
        "-ar",
        "44100",
        "-shortest",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    _run(cmd)
    return dest


def concat_clips(clips: list[Path], dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    list_file = dest.with_suffix(".concat.txt")
    lines = []
    for clip in clips:
        escaped = clip.resolve().as_posix().replace("'", r"'\''")
        lines.append(f"file '{escaped}'")
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_file),
        "-c",
        "copy",
        str(dest),
    ]
    _run(cmd)
    return dest


def burn_subtitles(video: Path, ass_file: Path, dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Escape the path for the ass/subtitles filter (Windows and special chars).
    ass_path = ass_file.resolve().as_posix().replace("\\", "\\\\").replace(":", r"\:").replace("'", r"\'")
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video),
        "-vf",
        f"ass={ass_path}",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(VIDEO_CRF),
        "-g",
        str(VIDEO_FPS),
        "-keyint_min",
        str(VIDEO_FPS),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    _run(cmd)
    return dest
