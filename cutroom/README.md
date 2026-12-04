# Cutroom
A local browser-based Reel editor. Upload a video with speech to shorten pauses, remove recognizable repeated takes, and add word-by-word Whisper captions. The editing prompt supports regular or large captions in white, gold, teal, or lime.

## Run locally
Install Python 3.12 and FFmpeg with libass subtitle support. From this directory run:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install openai-whisper==20250625
python app.py
```

The server opens a local browser tab. Whisper downloads the Turbo model on first use. Set REELS_MODELS to reuse an existing model directory. Download each result before closing the server, which stores exports temporarily.
