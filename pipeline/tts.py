"""Narration: gTTS, then espeak/espeak-ng, then an offline placeholder voice."""

from __future__ import annotations

import math
import re
import shutil
import struct
import subprocess
import wave
from pathlib import Path

from pipeline.config import WORDS_PER_MINUTE

SAMPLE_RATE = 22050


class TTSResult:
    def __init__(self, path: Path, provider: str, duration: float):
        self.path = path
        self.provider = provider
        self.duration = duration


def _word_count(text: str) -> int:
    return max(1, len(re.findall(r"[A-Za-zÀ-ÿ0-9']+", text)))


def estimate_duration(text: str) -> float:
    minutes = _word_count(text) / float(WORDS_PER_MINUTE)
    return max(1.6, minutes * 60.0)


def probe_duration(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"ffprobe failed on {path}")
    return max(0.2, float(result.stdout.strip()))


def _write_mono_wav(path: Path, samples: list[int], sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b"".join(struct.pack("<h", int(max(-32767, min(32767, s)))) for s in samples))


def _offline_placeholder(text: str, path: Path) -> None:
    """A soft, speech-timed tone so dry-run videos have an audio track without a network voice.

    This is not real speech. Subtitles carry the actual words.
    """
    tokens = re.findall(r"[A-Za-zÀ-ÿ0-9']+|[.!?]", text)
    if not tokens:
        tokens = ["..."]
    samples: list[int] = []
    # short leading and trailing silence
    pad = int(SAMPLE_RATE * 0.22)
    samples.extend([0] * pad)
    for token in tokens:
        if token in ".!?":
            samples.extend([0] * int(SAMPLE_RATE * 0.28))
            continue
        dur = 0.11 + 0.035 * min(len(token), 14)
        n = int(SAMPLE_RATE * dur)
        # Stable mid-range pitch with a little variation per word.
        seed = sum(ord(ch) for ch in token.lower())
        f0 = 130.0 + (seed % 28)
        for i in range(n):
            t = i / SAMPLE_RATE
            env = 1.0
            attack = int(0.02 * SAMPLE_RATE)
            release = int(0.04 * SAMPLE_RATE)
            if i < attack:
                env = i / max(1, attack)
            elif i > n - release:
                env = max(0.0, (n - i) / max(1, release))
            # Two mild harmonics, low volume.
            value = (
                0.22 * math.sin(2 * math.pi * f0 * t)
                + 0.08 * math.sin(2 * math.pi * f0 * 2 * t)
                + 0.04 * math.sin(2 * math.pi * (f0 * 3 + 40) * t)
            )
            samples.append(int(value * env * 8000))
        samples.extend([0] * int(SAMPLE_RATE * 0.07))
    samples.extend([0] * pad)
    # Guarantee the estimated spoken length so slides are not too short.
    min_len = int(estimate_duration(text) * SAMPLE_RATE)
    if len(samples) < min_len:
        samples.extend([0] * (min_len - len(samples)))
    _write_mono_wav(path, samples)


def _run_espeak(text: str, path: Path, language: str) -> bool:
    binary = shutil.which("espeak-ng") or shutil.which("espeak")
    if not binary:
        return False
    voice = "pt-br" if language.lower().startswith("pt") else "en"
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [binary, "-v", voice, "-s", "150", "-w", str(path), text],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and path.is_file() and path.stat().st_size > 44


def _run_gtts(text: str, path: Path, language: str) -> bool:
    try:
        from gtts import gTTS
    except ImportError:
        return False
    lang = "pt" if language.lower().startswith("pt") else "en"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        tts = gTTS(text=text, lang=lang, timeout=15)
        tts.save(str(path))
    except Exception:
        if path.exists():
            path.unlink()
        return False
    return path.is_file() and path.stat().st_size > 256


def synthesize(text: str, path: Path, language: str = "en", allow_network: bool = True) -> TTSResult:
    """Write narration audio for one scene. Always produces a playable wav/mp3."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    provider = "offline-placeholder"
    if allow_network:
        mp3_path = path.with_suffix(".mp3")
        if _run_gtts(text, mp3_path, language):
            # Normalize to wav so duration and ffmpeg concat stay simple.
            _to_wav(mp3_path, path)
            mp3_path.unlink(missing_ok=True)
            provider = "gtts"
    if provider != "gtts":
        wav_try = path.with_suffix(".wav")
        if _run_espeak(text, wav_try, language):
            if wav_try != path:
                _to_wav(wav_try, path)
                if wav_try != path:
                    wav_try.unlink(missing_ok=True)
            provider = "espeak"
        else:
            _offline_placeholder(text, path)
            provider = "offline-placeholder"
    if path.suffix.lower() != ".wav":
        wav_path = path.with_suffix(".wav")
        _to_wav(path, wav_path)
        path = wav_path
    duration = probe_duration(path)
    return TTSResult(path=path, provider=provider, duration=duration)


def _to_wav(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-c:a",
        "pcm_s16le",
        str(dest),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not dest.is_file():
        raise RuntimeError(result.stderr.strip() or f"ffmpeg could not convert {src} to wav")
