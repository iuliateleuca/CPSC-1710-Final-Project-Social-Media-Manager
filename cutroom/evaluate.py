"""Run Cutroom on several clips and print a results table (markdown).

    python evaluate.py clip1.mp4 clip2.mp4 clip3.mp4 clip4.mp4 clip5.mp4

For each clip it runs the same analysis and render the app runs, with the suggestions
that are checked by default, and measures what happened. Reels are saved in ./eval_out/.
"""
import json, shutil, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

import app
from takes import merge_cuts


def seconds(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)['format']['duration'])


def evaluate(clip, outdir):
    folder = Path(tempfile.mkdtemp())
    shutil.copy(clip, folder / 'input')
    key = Path(clip).name
    app.jobs[key] = job = dict(state='working', status='Queued', _folder=folder)
    app.gate.acquire()        # the app's own analysis and render release this lock when they finish
    t0 = time.time()
    app.analyze(key, folder)
    t_analyze = time.time() - t0
    if job['state'] != 'review':
        return dict(clip=key, error=job.get('error', 'analysis failed'))
    items = job['proposals']
    ids = [p['id'] for p in items if p['checked']]
    removed = sum(b - a for a, b in merge_cuts(items, ids))
    app.gate.acquire()
    t0 = time.time()
    app.render(key, folder, ids, '', ())
    t_render = time.time() - t0
    if job['state'] != 'ready':
        return dict(clip=key, error='render failed')
    outdir.mkdir(exist_ok=True)
    shutil.copy(folder / 'reel.mp4', outdir / f'{Path(clip).stem}-reel.mp4')
    kinds = Counter(p['kind'] for p in items)
    row = dict(clip=key, length=seconds(clip), words=len(job['words']), shown=len(items), kinds=dict(kinds),
               default_on=len(ids), removed=removed, reel=seconds(folder / 'reel.mp4'), t_analyze=t_analyze, t_render=t_render)
    shutil.rmtree(folder, ignore_errors=True)
    return row


if __name__ == '__main__':
    clips = sys.argv[1:]
    if not clips:
        sys.exit(__doc__)
    rows = [evaluate(c, Path('eval_out')) for c in clips]
    kind_names = ['filler', 'pause', 'repeat', 'stutter', 'cue', 'soft_filler']
    print('\n| Clip | Length (s) | Words heard | Suggestions | filler | pause | repeat | stutter | cue | you know / I mean | On by default | Removed (s) | Reel (s) | Analysis (s) | Render (s) |')
    print('|' + '---|' * 15)
    for r in rows:
        if 'error' in r:
            print(f"| {r['clip']} | {r['error']} |" + ' |' * 13)
            continue
        k = r['kinds']
        print(f"| {r['clip']} | {r['length']:.1f} | {r['words']} | {r['shown']} | " + ' | '.join(str(k.get(n, 0)) for n in kind_names) +
              f" | {r['default_on']} | {r['removed']:.1f} | {r['reel']:.1f} | {r['t_analyze']:.0f} | {r['t_render']:.0f} |")
