import re
from difflib import SequenceMatcher

def token(word):
    return re.sub(r'[^\w]+', '', word.casefold()).replace('ё','е')

def plan(segments, silences):
    words = [w for s in segments for w in s.get('words',[]) if w['end'] > w['start']]
    units = []
    for w in words:
        if not units or w['start']-units[-1][-1]['end'] >= .65 or re.search(r'[.!?…][»"]?$',units[-1][-1]['word']):
            units.append([])
        units[-1].append(w)
    texts = [[token(w['word']) for w in u] for u in units]
    cuts = [(a+.15,b-.18) for a,b in silences if b-a>.8]
    removed = []
    for i,unit in enumerate(units):
        line = ' '.join(texts[i])
        reason = None
        if re.fullmatch(r'(еще разик с самого нуля|давай еще раз|еще раз дубль|начнем заново|let me start (over|again)|cut that take|scratch that)',line):
            reason = 'Recording cue'
        for j in range(i+1,len(units)):
            if units[j][0]['start']-unit[-1]['end']>90: break
            a,b=texts[i],texts[j]
            if len(a)<3: continue
            if len(b)>=len(a) and a==b[:len(a)]:
                reason='Repeated line or restarted phrase'
                break
            if min(len(a),len(b))>=6 and SequenceMatcher(None,a,b,autojunk=False).ratio()>=.84:
                reason='Repeated take'
                break
        if reason:
            previous=units[i-1][-1]['end'] if i else 0
            following=units[i+1][0]['start'] if i+1<len(units) else unit[-1]['end']+.12
            cuts.append((max(previous,unit[0]['start']-.10),min(following,unit[-1]['end']+.12)))
            removed.append(dict(reason=reason,text=' '.join(w['word'].strip() for w in unit)))
    merged=[]
    for a,b in sorted(cuts):
        if b<=a: continue
        if merged and a<=merged[-1][1]: merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else: merged.append((a,b))
    return merged,removed
