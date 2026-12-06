# CPSC-1710-Final-Project-Social-Media-Manager

Cutroom is a local app that cuts the ums, pauses and repeated takes out of talking-head videos. To run it, see [cutroom/README.md](cutroom/README.md).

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

We ran Cutroom on 5 clips. For each one, the table shows what it suggested, what it removed with the default settings, and how long it took. The last three columns are counted by hand after reviewing each clip.

We ran Cutroom on 2 clips, with the default settings and no manual edits. The table shows what it suggested, what it removed, and how long it took. The last two columns come from watching the finished Reels.

| Clip | Length (s) | Words heard | Suggestions | Fillers | Pauses | Repeated words | On by default | Removed (s) | Reel (s) | Analysis (s) | Render (s) | Ums or uhs still heard | Repeats still heard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clip1.mp4 | 33.4 | 33 | 10 | 3 | 5 | 2 | 10 | 11.2 | 22.3 | 17 | 6 | 3 | 0 |
| IMG_8742.MOV | 27.3 | 32 | 7 | 1 | 5 | 1 | 7 | 9.2 | 18.2 | 19 | 12 | 0 | 2 |
**What worked.** Cutroom was best at pauses. In clip1, it made 5 pause cuts, and 33.4 seconds became 22.3 seconds. In IMG_8742.MOV, 27.3 seconds became 18.2 seconds. Each clip took under 20 seconds to analyze and under 15 seconds to render.

**What it missed.** In clip1, Cutroom listed 3 ums and uhs, and 3 were still audible in the Reel, at about 2, 6 and 18 seconds. The first one came right before "testing". In IMG_8742.MOV, no ums or uhs were left, but "Take two" was still repeated at about 4 seconds, and "Yes, Angela" at about 14 seconds. The repeat rules need a sentence of three or more words, or the same words back to back with no full stop between them. Those two repeats are shorter than that.

**The joins.** Where a pause was removed, the cut sometimes sounded abrupt. The video jumps straight from one sentence to the next, with no fade.

Whisper also wrote "Cutroom" as "cut room" in IMG_8742.MOV, so the captions show it as two words.
Sample output from the 33-second clip. Crossed-out words were cut:

[PASTE THE REAL TRANSCRIPT HERE, with cut words crossed out like this: Before: So um these just came in today. After: ~~So um these just came in today.~~ So these just came in today.]

<!-- REMOVE THIS LINE WHEN THE IMAGES ARE IN docs/images

![Review screen: the transcript with cut words struck through](docs/images/review.png)
*Figure 1. The review screen. Cut words are struck through.*

![Preview with the edit panel under it](docs/images/preview-edit.png)
*Figure 2. Pausing the preview on a leftover "uh" and cutting it.*

![One captioned frame from the final Reel](docs/images/reel-frame.png)
*Figure 3. A frame from the exported Reel.*

![Six seconds of the exported Reel](docs/images/reel-demo.gif)


## Discussion

**What surprised us.** Cutroom made mistakes often. After the automatic cuts, some ums were still there and some transitions sounded jittery. For example, in Angela's original clip at about 12 seconds, Cutroom left out an um that ideally should have been cut. Instances like this are why we added manual editing. Users can highlight words in the transcript to cut or restore them. They can also nudge where a cut starts and ends, to mark a sound or cut a pause Whisper missed. Finally, users can pause the edited preview on a leftover "uh" to make refinements.

**Why the human stays in charge.** The creator films the video and approves every cut. That keeps the result feeling real, not generated. At Cutroom, we want to ensure that the human stays in the loop and keeps the creative direction.

**What comes next.** We would love to add music and sound effects. Specifically, the owner could approve the tool's suggestions. Another idea is to try more advanced editing, like motion graphics and animations.
