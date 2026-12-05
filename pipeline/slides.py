"""Render simple vertical text slides with Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pipeline.config import VIDEO_HEIGHT, VIDEO_WIDTH
from pipeline.scenes import Scene

BG = (14, 17, 22)
PANEL = (22, 27, 34)
ACCENT = (240, 180, 41)
TEXT = (245, 245, 240)
MUTED = (168, 176, 184)
RULE = (52, 60, 70)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "DejaVuSans.ttf",
]
FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "DejaVuSans-Bold.ttf",
]


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    # Split any leftover oversized token.
    fitted: list[str] = []
    for line in lines:
        if draw.textlength(line, font=font) <= max_width:
            fitted.append(line)
            continue
        chunk = ""
        for ch in line:
            if chunk and draw.textlength(chunk + ch, font=font) > max_width:
                fitted.append(chunk)
                chunk = ch
            else:
                chunk += ch
        if chunk:
            fitted.append(chunk)
    return fitted


def render_slide(scene: Scene, dest: Path, total_scenes: int) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), BG)
    draw = ImageDraw.Draw(img)

    heading_font = _load_font(FONT_BOLD_CANDIDATES, 84)
    body_font = _load_font(FONT_CANDIDATES, 56)
    footer_font = _load_font(FONT_CANDIDATES, 32)
    kicker_font = _load_font(FONT_BOLD_CANDIDATES, 28)

    margin = 96
    # Accent bar at the top.
    draw.rectangle([0, 0, VIDEO_WIDTH, 18], fill=ACCENT)

    # Soft panel behind the text.
    panel_top, panel_bottom = 360, 1560
    draw.rounded_rectangle(
        [64, panel_top, VIDEO_WIDTH - 64, panel_bottom],
        radius=36,
        fill=PANEL,
    )
    draw.rectangle([64, panel_top, 80, panel_bottom], fill=ACCENT)

    kicker = "FACELESS PIPELINE"
    draw.text((margin + 8, panel_top + 56), kicker, font=kicker_font, fill=ACCENT)

    max_text_width = VIDEO_WIDTH - margin * 2 - 24
    heading_lines = _wrap(draw, scene.heading, heading_font, max_text_width)
    body_lines = _wrap(draw, scene.on_screen, body_font, max_text_width)

    y = panel_top + 130
    for line in heading_lines:
        draw.text((margin + 8, y), line, font=heading_font, fill=TEXT)
        bbox = draw.textbbox((margin + 8, y), line, font=heading_font)
        y = bbox[3] + 16

    y += 18
    draw.rectangle([margin + 8, y, margin + 180, y + 8], fill=ACCENT)
    y += 48

    for line in body_lines:
        draw.text((margin + 8, y), line, font=body_font, fill=MUTED)
        bbox = draw.textbbox((margin + 8, y), line, font=body_font)
        y = bbox[3] + 18

    footer = f"{scene.index} / {total_scenes}"
    fw = draw.textlength(footer, font=footer_font)
    draw.text((VIDEO_WIDTH - margin - fw, 48), footer, font=footer_font, fill=MUTED)

    img.save(dest, "PNG")
    return dest
