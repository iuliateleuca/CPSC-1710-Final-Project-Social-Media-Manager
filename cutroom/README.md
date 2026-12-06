# Cutroom

A local browser-based editor for talking-head videos. Upload a clip, and Cutroom **suggests** cuts: ums and uhs, long pauses, repeated takes and spoken "start over" cues. You play each suggestion, untick the ones you want to keep, and only then does it cut. It exports a vertical 1080x1920 MP4 with word-by-word captions.

Nothing is cut until you approve it. You can change your picks and render again without re-uploading.

You can also highlight words in the transcript. A small **Cut** tag appears above them. Press it to remove those words, or press **Restore** to bring cut words back. Whisper sometimes leaves "um" and "uh" out of its transcript. The review screen shows what Whisper heard, and lets you mark the start and end of any sound it missed and add your own cut.

## What it suggests

| Suggestion | Checked by default | How it is found |
|---|---|---|
| Filler word (um, uh, er, hmm) | yes | Whisper word timestamps |
| Long pause (over 0.85 s) | yes | ffmpeg `silencedetect` |
| Repeated take or restarted phrase | yes (the earlier take is cut) | Text similarity between sentences |
| Spoken cue ("scratch that", "let me start over") | yes | Exact phrase match |
| Repeated word ("I I think", "the the") | yes (the first copy is cut) | Word timestamps |
| "you know", "I mean" | **no** (your call) | Whisper word timestamps |

## Run it

This is a small Python program that runs on your own computer. It is not an installer.

1. Install Python 3.12 and the **full** FFmpeg build. The plain `ffmpeg` Homebrew formula cannot draw captions, so the last step would fail. On a Mac with Homebrew: `brew install python@3.12 ffmpeg-full`, then in every Terminal window, before starting the app: `export PATH="/opt/homebrew/opt/ffmpeg-full/bin:$PATH"`
2. Clone the repo and go into this folder: `git clone https://github.com/iuliateleuca/CPSC-1710-Final-Project-Social-Media-Manager.git`, then `cd CPSC-1710-Final-Project-Social-Media-Manager/cutroom`
3. Create an environment and install Whisper:
   ```sh
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install openai-whisper==20250625
   ```
4. Start it: `python app.py`. A browser tab opens on `127.0.0.1`.
5. Choose a video with speech (try 30 to 60 seconds first), click **Find cuts**, review the list, then click **Preview Reel**. The preview is the real finished video, with the cuts, captions and colors. If something is still wrong, edit and preview again. If it looks right, click **Download** to save it to your Downloads folder.

The first run downloads Whisper's Turbo model (over 1 GB). Set `REELS_MODELS` to reuse a model folder you already have. Whisper runs on the CPU here, so allow a minute or more for a short clip.

Everything stays on your computer. Videos are kept in a temporary folder that is deleted when you stop the server (Ctrl+C). Download your Reel before you stop it.

## Troubleshooting

- **"Processing failed" in the browser:** the real reason is printed in the Terminal, on a line starting with `[cutroom]`.
- **`CERTIFICATE_VERIFY_FAILED` while Whisper downloads its model** (a VPN or security software is re-signing HTTPS traffic). Export your Mac's trusted certificates and point Python at them, then retry:
  ```sh
  security find-certificate -a -p /Library/Keychains/System.keychain /System/Library/Keychains/SystemRootCertificates.keychain ~/Library/Keychains/login.keychain-db > ~/macos-ca.pem
  export SSL_CERT_FILE=$HOME/macos-ca.pem
  ```
  This is only needed for the first run. The model is saved afterwards.
- **`FileNotFoundError` right after uploading:** ffmpeg is not on the path of the window running the app. Run `which ffmpeg`.
- **Render fails at the captions step:** your ffmpeg lacks libass. Check with `ffmpeg -filters | grep subtitles`, and install `ffmpeg-full` as above.
- **iPhone video:** `.mov` files from an iPhone are large (4K). If things are slow, convert first: `ffmpeg -i clip.MOV -map 0:v:0 -map 0:a:0 -vf "scale=1080:1920:force_original_aspect_ratio=decrease" -c:v libx264 -preset veryfast -crf 20 -c:a aac clip.mp4`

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
