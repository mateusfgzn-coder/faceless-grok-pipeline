"""Generate a video script with the xAI Grok API, or load the bundled sample."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import requests

from pipeline.config import api_base, api_key
from pipeline.scenes import VideoScript, load_script_json, script_from_data

DATA_DIR = Path(__file__).resolve().parent / "data"
SAMPLE_FILES = {
    "en": DATA_DIR / "sample_en.json",
    "pt": DATA_DIR / "sample_pt.json",
}

SYSTEM_PROMPT = """You write short scripts for faceless YouTube videos.
The creator never appears on camera. Visuals are simple text slides.
Return ONLY valid JSON with this shape:
{
  "title": "string, catchy but honest, max 70 characters",
  "description": "string, 2-4 short paragraphs for the YouTube description. No fake view counts, subscriber counts, revenue, or testimonials.",
  "tags": ["3 to 12 short tags"],
  "scenes": [
    {
      "heading": "2 to 5 words for the slide title",
      "narration": "1 or 2 spoken sentences, plain language",
      "on_screen": "a short line to show on the slide"
    }
  ]
}
Write 5 to 7 scenes. Stay factual. Do not invent statistics, users, channels, or results.
The narration should sound natural when read aloud."""


def load_sample_script(language: str = "en", topic: str | None = None) -> VideoScript:
    lang = (language or "en").lower()
    path = SAMPLE_FILES.get(lang, SAMPLE_FILES["en"])
    if not path.is_file():
        path = SAMPLE_FILES["en"]
        lang = "en"
    script = load_script_json(path, language=lang, source="dry-run-sample")
    if topic:
        note = (
            f"Dry-run sample used in place of a live Grok script. Requested topic: {topic.strip()}"
            if lang != "pt"
            else f"Amostra de dry-run usada no lugar de um roteiro ao vivo do Grok. Tema pedido: {topic.strip()}"
        )
        script.description = f"{script.description.rstrip()}\n\n{note}"
    return script


def _extract_json(text: str) -> dict[str, Any]:
    raw = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        raw = fence.group(1)
    else:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            raw = raw[start : end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("The model response was not a JSON object.")
    return data


def generate_script(
    topic: str,
    model: str,
    language: str = "en",
    timeout: int = 90,
) -> VideoScript:
    key = api_key()
    if not key:
        raise RuntimeError(
            "XAI_API_KEY is not set. Put it in your environment or a local .env file, "
            "or run with --dry-run to use the bundled sample script."
        )
    lang_name = "Brazilian Portuguese" if language.lower().startswith("pt") else "English"
    user_prompt = (
        f"Write a faceless YouTube script in {lang_name} about this topic:\n\n{topic.strip()}\n\n"
        "Keep it short enough for a vertical video of about 30 to 60 seconds."
    )
    url = f"{api_base()}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.6,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout,
    )
    if response.status_code >= 400:
        detail = response.text.strip()[:400]
        raise RuntimeError(
            f"xAI API request failed with HTTP {response.status_code}: {detail}"
        )
    body = response.json()
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected xAI API response: {body!r}") from exc
    data = _extract_json(content)
    return script_from_data(data, language=language, source=f"xai:{model}")
