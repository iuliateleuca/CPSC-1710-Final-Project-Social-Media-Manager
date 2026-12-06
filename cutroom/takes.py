"""Decides what could be cut from a talking-head video.

propose() returns a list of *proposed* cuts. Nothing is cut until the owner
approves it in the review screen. merge_cuts() turns the approved ones into
non-overlapping time ranges for ffmpeg.
"""
import re
from difflib import SequenceMatcher

# Cut by default: sounds with no meaning.
FILLERS = {'um', 'umm', 'uh', 'uhh', 'uhm', 'er', 'erm', 'ah', 'eh', 'hmm', 'hm', 'mm', 'mmm'}
# Proposed but NOT checked by default: these can carry personality.
SOFT_FILLERS = [('you', 'know'), ('i', 'mean')]


def token(word):
    return re.sub(r'[^\w]+', '', word.casefold()).replace('ё', 'е')


def _context(words, i, n, size=3):
    before = ' '.join(w['word'].strip() for w in words[max(0, i - size):i])
    after = ' '.join(w['word'].strip() for w in words[i + n:i + n + size])
    middle = ' '.join(w['word'].strip() for w in words[i:i + n])
    return f"{before} [{middle}] {after}".strip()


def propose(segments, silences):
    all_words = [w for s in segments for w in s.get('words', []) if w['end'] > w['start']]
    toks = [token(w['word']) for w in all_words]
    items = []

    # 1. Filler words (um, uh, ...). Cut only the word, never into its neighbours.
    for i, t in enumerate(toks):
        if t not in FILLERS:
            continue
        w = all_words[i]
        lo = all_words[i - 1]['end'] if i else 0
        hi = all_words[i + 1]['start'] if i + 1 < len(all_words) else w['end'] + .05
        a, b = max(lo, w['start'] - .03), min(hi, w['end'] + .03)
        if b > a:
            items.append(dict(kind='filler', reason='Filler word', text=w['word'].strip(),
                              context=_context(all_words, i, 1), start=a, end=b, checked=True))

    # 2. Softer fillers ("you know", "I mean"): shown, but off until the owner opts in.
    for i in range(len(toks) - 1):
        if (toks[i], toks[i + 1]) in SOFT_FILLERS:
            a_w, b_w = all_words[i], all_words[i + 1]
            lo = all_words[i - 1]['end'] if i else 0
            hi = all_words[i + 2]['start'] if i + 2 < len(all_words) else b_w['end'] + .05
            a, b = max(lo, a_w['start'] - .03), min(hi, b_w['end'] + .03)
            if b > a:
                items.append(dict(kind='soft_filler', reason='Maybe filler (your call)',
                                  text=f"{a_w['word'].strip()} {b_w['word'].strip()}",
                                  context=_context(all_words, i, 2), start=a, end=b, checked=False))

    # 2b. Doubled words and phrases ("I I think", "the the", "I think I think"). Fillers in between are ignored.
    core = [i for i, tk in enumerate(toks) if tk not in FILLERS]
    for n in (3, 2, 1):
        for k in range(len(core) - 2 * n + 1):
            first, second = core[k:k + n], core[k + n:k + 2 * n]
            if [toks[i] for i in first] != [toks[i] for i in second]:
                continue
            last_first, b_w = all_words[first[-1]], all_words[second[0]]
            if b_w['start'] - last_first['end'] > .6 or re.search(r'[.!?…]$', last_first['word']):
                continue
            lo = all_words[first[0] - 1]['end'] if first[0] else 0
            a, b = max(lo, all_words[first[0]]['start'] - .03), b_w['start'] - .01
            if b > a and not any(it['kind'] == 'stutter' and it['start'] <= a and it['end'] >= b for it in items):
                items.append(dict(kind='stutter', reason='Repeated word', checked=True,
                                  text=' '.join(all_words[i]['word'].strip() for i in first),
                                  context=_context(all_words, first[0], first[-1] - first[0] + 1), start=a, end=b))

    # 3. Long pauses.
    for a, b in silences:
        if b - a > .8:
            items.append(dict(kind='pause', reason='Long pause', text=f"{b - a:.1f}s of silence",
                              context='', start=a + .15, end=b - .18, checked=True))

    # 4. Repeated takes, restarted phrases and spoken "start over" cues.
    #    Fillers are ignored here so "so um these came in" still matches "so these came in".
    units = []
    for w in all_words:                      # split into sentences using ALL words, so a filler keeps its gap closed
        if not units or w['start'] - units[-1][-1]['end'] >= .65 or re.search(r'[.!?…][»"]?$', units[-1][-1]['word']):
            units.append([])
        units[-1].append(w)
    units = [[w for w in u if token(w['word']) not in FILLERS] for u in units]
    units = [u for u in units if u]
    texts = [[token(w['word']) for w in u] for u in units]
    for i, unit in enumerate(units):
        line = ' '.join(texts[i])
        reason = kind = None
        if re.fullmatch(r'(еще разик с самого нуля|давай еще раз|еще раз дубль|начнем заново|let me start (over|again)|cut that take|scratch that)', line):
            reason, kind = 'Recording cue', 'cue'
        for j in range(i + 1, len(units)):
            if units[j][0]['start'] - unit[-1]['end'] > 90:
                break
            a, b = texts[i], texts[j]
            if len(a) < 3:
                continue
            if len(b) >= len(a) and a == b[:len(a)]:
                reason, kind = 'Repeated line or restarted phrase', 'repeat'
                break
            if min(len(a), len(b)) >= 6 and SequenceMatcher(None, a, b, autojunk=False).ratio() >= .84:
                reason, kind = 'Repeated take', 'repeat'
                break
        if reason:
            previous = units[i - 1][-1]['end'] if i else 0
            following = units[i + 1][0]['start'] if i + 1 < len(units) else unit[-1]['end'] + .12
            a = max(previous, unit[0]['start'] - .10)
            b = min(following, unit[-1]['end'] + .12)
            if b > a:
                items.append(dict(kind=kind, reason=reason, context='',
                                  text=' '.join(w['word'].strip() for w in unit),
                                  start=a, end=b, checked=True))

    items.sort(key=lambda x: (x['start'], x['end']))
    for n, item in enumerate(items):
        item['id'] = n
        item['start'], item['end'] = round(item['start'], 3), round(item['end'], 3)
    return items


def merge_cuts(items, approved_ids):
    """Approved proposals -> sorted, non-overlapping (start, end) ranges."""
    approved = set(approved_ids)
    ranges = sorted((i['start'], i['end']) for i in items if i['id'] in approved and i['end'] > i['start'])
    merged = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged
