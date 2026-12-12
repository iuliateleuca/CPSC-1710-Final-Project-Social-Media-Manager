# Cutroom

**[Watch the 99-second demo](docs/Cutroom-Demo-v3.mp4)**

The footage and screenshots are ours. The demo was edited with AI (zooms, captions and music) from those materials, following Angela's directions.

**Edit a talking-head video by editing its transcript.** Cutroom suggests cuts (ums, long pauses, repeated takes), the creator approves each one, and it exports a vertical Reel with word-by-word captions. Everything runs on your own computer. To run it, see [cutroom/README.md](cutroom/README.md).

![Six seconds of a Reel exported by Cutroom (clip1, default cuts)](docs/images/reel-demo.gif)

CPSC 1710 final project, December 2026. Team: Iulia Teleuca, Angela Wang, Nishtha Bahal.

## Introduction

After Iulia built the first version, Angela recorded a 33-second clip in her room to test and refine Cutroom. In the clip, she said "um" on purpose, paused too long on purpose, and repeated one line twice on purpose. Then she tried to clean it up with Cutroom.

Typically, Angela uses CapCut to edit her videos, cutting the clip by frames. She would drag the playhead, find each um, and trim it by hand. It was a very tedious and manual process. Cutting from a transcript, on the other hand, is much easier. You read the words and delete the ones you don't want.

We built Cutroom to make video editing as effortless as possible. Cutroom listens to a talking-head video, writes down every word, and suggests cuts: ums, long pauses, repeated lines. Then the creator approves each cut, before exporting a vertical 1080x1920 Reel with word-by-word captions.

We especially hope that Cutroom helps small business owners. It began in New Haven, where we often spotted small businesses posting AI-generated posters. Unfortunately, we noticed that the posters had the perverse effect of making consumers less interested in the business. That's because what makes us care is not AI designs, but real people and real moments.

Our initial proposal planned a full weekly content planner with captions and Instagram publishing. Eventually we narrowed it to the editing step, to focus on one very important core functionality. Cutroom reflects our belief that AI should do the tedious editing, while real people should film the creatives.

## Methods and Results

### Methods

Cutroom is a local Python app. A clip goes through six steps.

1. **Listen.** ffmpeg pulls out the audio as 16 kHz mono. Its `silencedetect` filter marks every silence longer than 0.85 s at -38 dB.
2. **Transcribe.** Whisper (the Turbo model) writes down every word with a start and end time. Whisper tends to drop "um" and "uh". So we start it with a prompt full of fillers ("Umm, so, uh... you know, hmm"). This helps, but does not fix it.
3. **Suggest cuts.** Plain rules read the word timings and propose cuts. Each one is a time range with a reason.
   - *Filler words* (um, uh, er, hmm): cut the word only, with 0.03 s of padding, never into the neighbouring words.
   - *Long pauses*: cut the silence but keep a short beat on each side (0.15 s before, 0.18 s after), so speech does not sound rushed.
   - *Repeated words and phrases* ("I I think"): one to three words said twice in a row, with less than 0.6 s between them. The first copy goes.
   - *Repeated takes*: a sentence of three or more words that the next sentence starts with, or two similar sentences (similarity at least 0.84, at least six words, within 90 s). The earlier take goes.
   - *Spoken cues* ("scratch that", "let me start over"): the cue and the line before it.
   - "you know" and "I mean" are shown but left unchecked, because they can be part of someone's voice.
4. **Human approval.** Nothing is cut until the creator approves it. They can untick a suggestion, highlight words in the transcript to cut or restore them, nudge the start and end of a cut, or mark a sound Whisper missed and cut it.
5. **Render.** The approved cuts are removed frame by frame at 30 fps, and the video is scaled and padded to 1080x1920. Caption timings are shifted onto the new, shorter timeline. Captions are drawn onto the video as word-by-word text. Color and size come from the creator's own words, such as "large gold captions".
6. **Preview, then download.** The preview is the real rendered video, not a mock-up. Download only saves that same file. If the creator still hears an "uh", they can pause the preview on it and cut it. The app maps that preview time back to the original footage.

**Why a human in the loop.** Whisper misses fillers, and cutting a meaningful word is worse than leaving an "um". So the tool suggests, and the creator decides.

**Testing.** 10 automated tests check the cutting rules, and run the whole flow (upload, approve, render, save) on a synthetic video.

### Results

We ran Cutroom on 2 clips, with the default settings and no manual edits. The table shows what it suggested, what it removed, and how long it took. The last two columns come from watching the finished Reels.

| Clip | Length (s) | Words heard | Suggestions | Fillers | Pauses | Repeated words | On by default | Removed (s) | Reel (s) | Analysis (s) | Render (s) | Ums or uhs still heard | Repeats still heard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clip1.mp4 | 33.4 | 33 | 10 | 3 | 5 | 2 | 10 | 11.2 | 22.3 | 17 | 6 | 3 | 0 |
| IMG_8742.MOV | 27.3 | 32 | 7 | 1 | 5 | 1 | 7 | 9.2 | 18.2 | 19 | 12 | 0 | 2 |

**Main finding: pauses worked, fillers were hit and miss.** Pauses were cut in both clips. In clip1, all 3 ums and uhs were still audible in the finished Reel, while the 1 filler in IMG_8742.MOV was gone.

**What worked.** In our two test clips, Cutroom was best at pauses. In clip1, it made 5 pause cuts, and 33.4 seconds became 22.3 seconds. In IMG_8742.MOV, 27.3 seconds became 18.2 seconds. Each clip took under 20 seconds to analyze and under 15 seconds to render.

**What it missed.** In clip1, Cutroom listed 3 ums and uhs, and 3 were still audible in the Reel, at about 2, 6 and 18 seconds. The first one came right before "testing". In IMG_8742.MOV, no ums or uhs were left, but "Take two" was still repeated at about 4 seconds, and "Yes, Angela" at about 14 seconds. The repeat rules need a sentence of three or more words, or the same words back to back with no full stop between them. Those two repeats are shorter than that. Two clips is a small sample, so we read these as examples, not as rates.

**The joins.** Where a pause was removed, the cut sometimes sounded abrupt. The render joins the video and audio with hard cuts and no fade, so the sound jumps from one sentence to the next. A short fade of about 50 milliseconds at each join would likely soften it. We have not added one yet.

Whisper also wrote "Cutroom" as "cut room" in IMG_8742.MOV, so the captions show it as two words.

Sample output from clip1. Words Cutroom marked for cutting are crossed out. The long pauses were cut too, but they are not words, so they do not show here.

Before: Hello, hello, um, testing, my name is Angela, and this is, um, a test run, a test run for our AI social media manager slash video editor final project, yes. Uh, testing complete.

After: ~~Hello,~~ hello, ~~um,~~ testing, my name is Angela, and this is, ~~um, a test run, a~~ test run for our AI social media manager slash video editor final project, ~~yes. Uh,~~ testing complete.

One thing stands out. Cutroom's cut for the first "um" ran from 2.09 s to 5.31 s, which is over three seconds. An "um" lasts well under one second. We think Whisper gave that um the wrong start and end times, which would explain why ums were still audible in the Reel.

![Review screen: the transcript with cut words struck through](docs/images/review.png)
*Figure 1. The review screen. Cut words are struck through.*

![Preview with the edit panel under it](docs/images/preview-edit.png)
*Figure 2. Pausing the preview on a leftover "uh" and cutting it by hand. This run has hand-made edits, so it is not one of the two default-settings runs in the table.*

Full Reels (click to watch):

- [clip1 with the default cuts only, 22 seconds](docs/clip1-reel.mp4). This is the run in the table.
- [clip1 after our hand edits, 19 seconds](docs/final-reel.mp4). This is the final Reel from the screenshot in Figure 2.

### Reproduce our results

After setting up Cutroom as described in [cutroom/README.md](cutroom/README.md), run these from the `cutroom` folder:

```sh
python evaluate.py ../docs/raw/clip1.mp4 ../docs/raw/clip2.mp4   # prints a results table and saves the Reels to eval_out/
python show_cuts.py ../docs/raw/clip1.mp4                  # prints the Before and After transcript
```

Our two test clips are in `docs/raw/`. `clip2.mp4` is the clip called IMG_8742.MOV in the table. We shrank both from 4K to 1080x1920 so they fit on GitHub, so your numbers may differ slightly from ours.

Whisper's output can differ slightly between machines and versions, so timings may not match exactly.


## Discussion

**What surprised us.** Cutroom made mistakes often. In clip1, it listed 3 ums and uhs, but we still heard all 3 in the finished Reel, at about 2, 6 and 18 seconds. Even when a cut worked, the join could sound abrupt. That is why we added manual editing. Users can highlight words in the transcript to cut or restore them. They can also nudge where a cut starts and ends, or mark a sound Whisper missed. And they can pause the edited preview on a leftover "uh" and cut it right there.

**Why the human stays in charge.** The creator films the video and approves every cut. That keeps the result feeling real, not generated. At Cutroom, we want to ensure that the human stays in the loop and keeps the creative direction.

**Caveats.** We tested only 2 clips, both recorded by our team with mistakes made on purpose. We counted leftover ums by ear, not against a hand-labelled list of every um and pause. We did not time Cutroom against editing the same clip in CapCut. Filler detection is tuned for English only.

**Broader implications.** For short social video, the model's mistakes are exactly the ones viewers notice, so a tool that suggests and explains, then lets a person decide, is more useful than one-click automation. This matters most for small businesses whose appeal is being real.

**What comes next.** We would like to add a short fade at each join, so the cuts sound smoother. We think Whisper's timestamps for ums and uhs can be slightly off, so we would also test wider cuts around them. After that, we would love to add music and sound effects, where the owner approves the tool's suggestions. Another idea is more advanced editing, like motion graphics and animations.
