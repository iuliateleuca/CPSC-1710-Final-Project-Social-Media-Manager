# Cutroom

A local browser-based editor for talking-head videos. Upload a clip, and Cutroom **suggests** cuts: ums and uhs, long pauses, repeated takes and spoken "start over" cues. You play each suggestion, untick the ones you want to keep, and only then does it cut. It exports a vertical 1080x1920 MP4 with word-by-word captions.

Nothing is cut until you approve it. You can change your picks and render again without re-uploading.

## What it suggests

| Suggestion | Checked by default | How it is found |
|---|---|---|
| Filler word (um, uh, er, hmm) | yes | Whisper word timestamps |
| Long pause (over 0.85 s) | yes | ffmpeg `silencedetect` |
| Repeated take or restarted phrase | yes (the earlier take is cut) | Text similarity between sentences |
| Spoken cue ("scratch that", "let me start over") | yes | Exact phrase match |
| "you know", "I mean" | **no** (your call) | Whisper word timestamps |

## Run it

This is a small Python program that runs on your own computer. It is not an installer.

1. Install Python 3.12 and FFmpeg (with libass). On a Mac with Homebrew: `brew install python@3.12 ffmpeg`
2. Clone the repo and go into this folder: `git clone https://github.com/iuliateleuca/CPSC-1710-Final-Project-Social-Media-Manager.git`, then `cd CPSC-1710-Final-Project-Social-Media-Manager/cutroom`
3. Create an environment and install Whisper:
   ```sh
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install openai-whisper==20250625
   ```
4. Start it: `python app.py`. A browser tab opens on `127.0.0.1`.
5. Choose a video with speech (try 30 to 60 seconds first), click **Find cuts**, review the list, then click **Create Reel**.

The first run downloads Whisper's Turbo model (over 1 GB). Set `REELS_MODELS` to reuse a model folder you already have. Whisper runs on the CPU here, so allow a minute or more for a short clip.

Everything stays on your computer. Videos are kept in a temporary folder that is deleted when you stop the server (Ctrl+C). Download your Reel before you stop it.

## Settings

- `CUTROOM_LANGUAGE` (default `en`): language Whisper listens for. Um/uh detection is tuned for English. For another language, set it to that language code, or to an empty value to auto-detect. Only the "start over" phrases in `takes.py` are language-specific (English and Russian).
- `CUTROOM_PORT`: fixed port instead of a random one.
- Caption prompt: type for example "large gold captions". Colors: white, gold, teal, lime. Sizes: regular or large.

## Run the tests

```sh
pip install pytest
python -m pytest tests
```

`tests/test_takes.py` checks the cutting rules. `tests/test_pipeline.py` runs the whole upload, review, approve and render flow against a synthetic video with a fixed transcript (Whisper is swapped out), so it needs only FFmpeg.

## Known limits

- Whisper often leaves "um" and "uh" out of transcripts. Cutroom gives it a prompt full of fillers to help, but misses still happen, and word timestamps for fillers can be off by a fraction of a second. Listen to the result.
- Repeated-take detection works on sentences that start the same way or are very similar. It can miss a retake that is reworded.
- The Reel is a plain crop-and-pad to vertical, with no reframing on the speaker.
- One video at a time.
