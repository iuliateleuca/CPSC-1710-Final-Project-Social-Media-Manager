"""Print the transcript of one clip as Before and After lines, with cut words crossed out (markdown).

    python show_cuts.py clip1.mp4

Uses the same suggestions the app checks by default. Pauses are cut too, but they are not words, so they do not show here.
"""
import shutil, sys, tempfile
from pathlib import Path

import app

clip = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
folder = Path(tempfile.mkdtemp())
shutil.copy(clip, folder / 'input')
app.jobs['clip'] = job = dict(state='working', status='Queued', _folder=folder)
app.gate.acquire()
app.analyze('clip', folder)
if job['state'] != 'review':
    sys.exit(job.get('error', 'analysis failed'))
on = [p for p in job['proposals'] if p['checked']]
words = job['words']                                   # [word, start, end]
cut = [any(p['start'] <= (s + e) / 2 <= p['end'] for p in on) for _, s, e in words]
out, run = [], []
for (w, _, _), c in zip(words, cut):
    if c:
        run.append(w)
    else:
        if run:
            out.append('~~' + ' '.join(run) + '~~'); run = []
        out.append(w)
if run:
    out.append('~~' + ' '.join(run) + '~~')
print('\nCuts on by default:', ', '.join(f"{p['kind']} {p['start']:.2f}-{p['end']:.2f}s" for p in on))
print('\nBefore: ' + ' '.join(w for w, _, _ in words))
print('After:  ' + ' '.join(out) + '\n')
