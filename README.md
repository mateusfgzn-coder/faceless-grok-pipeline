# Faceless Grok Pipeline

A small, working Python pipeline that turns a topic into a vertical **1080×1920** faceless YouTube video.

In live mode, [Grok](https://docs.x.ai/) (via the xAI OpenAI-compatible API) writes the script. The rest of the run is local: the script is split into scenes, each scene gets a text-to-speech track and a simple slide, FFmpeg builds an MP4 with burned-in subtitles, and a JSON file holds a title, description, and tags for a YouTube upload.

This repository is a straightforward starter. It does not claim production results, channel stats, or a live upload integration.

## How it works

```mermaid
flowchart LR
  A[Topic] --> B[Grok script<br/>xAI API]
  B --> C[Split into scenes]
  C --> D[TTS narration]
  C --> E[Pillow slides]
  D --> F[FFmpeg<br/>1080x1920 MP4]
  E --> F
  F --> G[YouTube metadata JSON]
```

Dry-run / offline mode skips the API call and uses a bundled sample script, so you can render a video without an `XAI_API_KEY`.

## Requirements

- Python 3.10 or newer
- [FFmpeg](https://ffmpeg.org/) and `ffprobe` on your `PATH` (H.264 / AAC)
- An [xAI API key](https://docs.x.ai/) only when you want a live script

Python packages (see `requirements.txt`): `requests`, `gTTS`, `Pillow`.

## Setup

```bash
git clone https://github.com/mateusfgzn-coder/faceless-grok-pipeline.git
cd faceless-grok-pipeline
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then add your key for live runs
```

## Usage

Render the bundled sample (no API key):

```bash
python main.py --dry-run
```

Portuguese sample script:

```bash
python main.py --dry-run --lang pt
```

Force the offline placeholder voice (no gTTS network call):

```bash
python main.py --dry-run --offline-tts
```

Generate a real script with Grok, then build the video:

```bash
export XAI_API_KEY=your_xai_api_key_here   # or put it in .env
python main.py --topic "How RSS feeds work" --lang en
```

Useful flags:

| Flag | Meaning |
| --- | --- |
| `--topic "..."` | Topic sent to Grok (also noted in dry-run metadata) |
| `--dry-run` / `--offline` | Use the bundled sample script, no API key |
| `--lang en` or `--lang pt` | Script and narration language |
| `--model grok-4` | xAI model name (or set `XAI_MODEL`) |
| `--output-dir output` | Where the MP4 and JSON are written |
| `--offline-tts` | Skip gTTS; use espeak if installed, otherwise a local placeholder track |

Outputs land in `output/` (ignored by git):

- `*.mp4` — vertical video with burned-in subtitles
- `*.youtube.json` — title, description, tags, and a few build details
- `*.script.json` — the script that was used
- `*.srt` — the same captions as a separate subtitle file

## Script generation (live mode)

The pipeline posts to the OpenAI-compatible endpoint:

`POST https://api.x.ai/v1/chat/completions`

The model name is configurable (`XAI_MODEL` or `--model`, default `grok-4`). The prompt asks Grok for JSON with a title, description, tags, and a list of scenes (`heading`, `narration`, `on_screen`). The instructions tell the model not to invent statistics, users, channels, or results.

Copy `.env.example` to `.env` and set `XAI_API_KEY`. Never commit `.env`.

## Narration

1. **gTTS** (network), unless you pass `--offline-tts`
2. **espeak** or **espeak-ng**, if the binary is on `PATH`
3. A quiet **offline placeholder** tone timed to the words, so a dry-run still produces a valid MP4 when no network voice is available. Subtitles carry the actual text. This placeholder is not real speech.

## Roadmap

Ideas for later, not implemented in this repo yet:

- Agent orchestration with **Grok Bots**: one bot researches a topic, another reviews the script, another proposes thumbnail text, then this pipeline renders the cut
- Closer use of **Grok Build** and the **xAI API / Bot** tools so those agents can run and test the pipeline themselves
- Optional YouTube Data API upload using the generated JSON (manual upload works today)
- Background music, hook clips, and a simple end screen
- Batch runs across a list of topics and languages

## Português

Este é um pipeline simples, em Python, para montar um vídeo vertical (1080×1920) sem aparecer em câmera: o Grok (API da xAI) escreve o roteiro, cada cena vira slide + narração, o FFmpeg junta tudo com legendas, e sai também um JSON com título, descrição e tags para o YouTube.

Para testar sem chave de API:

```bash
python main.py --dry-run --lang pt
```

No modo ao vivo, copie `.env.example` para `.env`, coloque a `XAI_API_KEY` e rode `python main.py --topic "seu tema" --lang pt`. O repositório não inventa números de views, inscritos ou resultados de canal.

## License

MIT © 2026 Mateus Oliveira
