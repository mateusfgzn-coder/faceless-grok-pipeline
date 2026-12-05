#!/usr/bin/env python3
"""Build a vertical faceless YouTube video from a topic."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pipeline.config import DEFAULT_LANG, DEFAULT_OUTPUT_DIR, default_model, load_dotenv
from pipeline.metadata import build_metadata, write_metadata
from pipeline.scenes import VideoScript
from pipeline.scriptgen import generate_script, load_sample_script
from pipeline.slides import render_slide
from pipeline.subtitles import write_ass, write_srt
from pipeline.tts import synthesize
from pipeline.video import burn_subtitles, concat_clips, render_scene_clip, require_ffmpeg


def _slug(text: str, fallback: str = "video") -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return (slug[:60] or fallback)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a 1080x1920 faceless video: Grok writes the script, "
            "the pipeline adds slides, narration, subtitles, and a YouTube metadata JSON."
        )
    )
    parser.add_argument(
        "--topic",
        default="What is a faceless YouTube video pipeline?",
        help="Topic for the script (used by the live API, and noted in dry-run metadata).",
    )
    parser.add_argument(
        "--dry-run",
        "--offline",
        dest="dry_run",
        action="store_true",
        help="Use the bundled sample script and skip the xAI API. No API key required.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for slides, audio, and the final MP4 (default: ./output).",
    )
    parser.add_argument("--model", default=None, help="xAI model name (default: XAI_MODEL or grok-4).")
    parser.add_argument(
        "--lang",
        default=DEFAULT_LANG,
        choices=["en", "pt"],
        help="Script and narration language.",
    )
    parser.add_argument(
        "--offline-tts",
        action="store_true",
        help="Do not call network text-to-speech (gTTS). Use espeak or the local placeholder voice.",
    )
    return parser.parse_args(argv)


def build(script: VideoScript, args: argparse.Namespace) -> Path:
    require_ffmpeg()
    out_dir: Path = args.output_dir
    work = out_dir / "work"
    slides_dir = work / "slides"
    audio_dir = work / "audio"
    clips_dir = work / "clips"
    for folder in (slides_dir, audio_dir, clips_dir):
        folder.mkdir(parents=True, exist_ok=True)

    print(f"Title: {script.title}")
    print(f"Scenes: {len(script.scenes)}  |  source: {script.source}")

    clips: list[Path] = []
    timed: list[tuple] = []
    providers: list[str] = []
    cursor = 0.0
    total = len(script.scenes)

    for scene in script.scenes:
        print(f"  [{scene.index}/{total}] {scene.heading}")
        slide = render_slide(scene, slides_dir / f"scene_{scene.label()}.png", total)
        audio = synthesize(
            scene.narration,
            audio_dir / f"scene_{scene.label()}.wav",
            language=script.language,
            allow_network=not args.offline_tts,
        )
        providers.append(audio.provider)
        clip = render_scene_clip(
            slide,
            audio.path,
            clips_dir / f"scene_{scene.label()}.mp4",
            audio.duration,
        )
        start = cursor
        end = cursor + audio.duration
        timed.append((scene, start, end))
        cursor = end
        clips.append(clip)
        print(f"      tts={audio.provider}  {audio.duration:.1f}s")

    slug = _slug(script.title)
    work_video = work / f"{slug}.pre.mp4"
    concat_clips(clips, work_video)
    write_srt(timed, out_dir / f"{slug}.srt")
    ass_path = write_ass(timed, work / f"{slug}.ass")
    final_video = out_dir / f"{slug}.mp4"
    print("Burning subtitles and writing the final MP4...")
    burn_subtitles(work_video, ass_path, final_video)

    tts_provider = providers[0] if len(set(providers)) == 1 else "mixed:" + ",".join(sorted(set(providers)))
    meta = build_metadata(
        script,
        final_video,
        topic=args.topic,
        model=None if args.dry_run else args.model,
        tts_provider=tts_provider,
        duration=cursor,
    )
    meta_path = write_metadata(meta, out_dir / f"{slug}.youtube.json")
    script_path = out_dir / f"{slug}.script.json"
    script_path.write_text(json.dumps(script.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print()
    print(f"Video:    {final_video}")
    print(f"Metadata: {meta_path}")
    print(f"Script:   {script_path}")
    print(f"Duration: {cursor:.1f}s")
    return final_video


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)
    args.model = args.model or default_model()
    try:
        if args.dry_run:
            script = load_sample_script(language=args.lang, topic=args.topic)
            print("Dry-run: using the bundled sample script (no xAI API call).")
        else:
            print(f"Requesting a script from {args.model} at the xAI API...")
            script = generate_script(args.topic, model=args.model, language=args.lang)
        build(script, args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
